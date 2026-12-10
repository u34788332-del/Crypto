import hashlib, hmac, struct, threading, time, requests, base58
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from mnemonic import Mnemonic
from ecdsa import SigningKey, SECP256k1
from Crypto.Hash import keccak
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

TIMEOUT = 8
HARDENED = 0x80000000
USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
ETH_RPCS = ["https://cloudflare-eth.com", "https://ethereum-rpc.publicnode.com"]

def sha256(d): return hashlib.sha256(d).digest()
def ripemd160(d):
    h = hashlib.new("ripemd160"); h.update(d); return h.digest()
def hash160(d): return ripemd160(sha256(d))
def keccak256(d):
    k = keccak.new(digest_bits=256); k.update(d); return k.digest()
def b58check_encode(p): return base58.b58encode(p + sha256(sha256(p))[:4]).decode()

def bip32_master_secp256k1(seed):
    I = hmac.new(b"Bitcoin seed", seed, hashlib.sha512).digest()
    return I[:32], I[32:]

def bip32_ckd_secp256k1(key, chain, index):
    if index >= HARDENED:
        data = b"\x00" + key + struct.pack(">I", index)
    else:
        pub = SigningKey.from_string(key, curve=SECP256k1).verifying_key.to_string("compressed")
        data = pub + struct.pack(">I", index)
    I = hmac.new(chain, data, hashlib.sha512).digest()
    child_int = (int.from_bytes(I[:32], "big") + int.from_bytes(key, "big")) % SECP256k1.order
    return child_int.to_bytes(32, "big"), I[32:]

def derive_secp256k1(seed, path):
    k, c = bip32_master_secp256k1(seed)
    for idx in path: k, c = bip32_ckd_secp256k1(k, c, idx)
    return k

def priv_to_comp_pub(priv): return SigningKey.from_string(priv, curve=SECP256k1).verifying_key.to_string("compressed")

def slip10_master_ed25519(seed):
    I = hmac.new(b"ed25519 seed", seed, hashlib.sha512).digest()
    return I[:32], I[32:]

def slip10_ckd_ed25519(key, chain, index):
    I = hmac.new(chain, b"\x00" + key + struct.pack(">I", index), hashlib.sha512).digest()
    return I[:32], I[32:]

def derive_sol_pubkey(seed):
    k, c = slip10_master_ed25519(seed)
    for idx in [44 + HARDENED, 501 + HARDENED, 0 + HARDENED, 0 + HARDENED]:
        k, c = slip10_ckd_ed25519(k, c, idx)
    pub = Ed25519PrivateKey.from_private_bytes(k).public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base58.b58encode(pub).decode()

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
def bech32_polymod(values):
    GEN = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i in range(5):
            if (b >> i) & 1: chk ^= GEN[i]
    return chk

def bech32_hrp_expand(hrp): return [ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp]
def bech32_create_checksum(hrp, data):
    pm = bech32_polymod(bech32_hrp_expand(hrp) + data + [0,0,0,0,0,0]) ^ 1
    return [(pm >> 5 * (5 - i)) & 31 for i in range(6)]

def convertbits(data, frombits, tobits, pad=True):
    acc = bits = 0; ret = []; maxv = (1 << tobits) - 1
    for value in data:
        acc = (acc << frombits) | value; bits += frombits
        while bits >= tobits:
            bits -= tobits; ret.append((acc >> bits) & maxv)
    if pad and bits: ret.append((acc << (tobits - bits)) & maxv)
    return ret

def encode_segwit(hrp, witver, witprog):
    data = [witver] + convertbits(witprog, 8, 5)
    return hrp + "1" + "".join([CHARSET[d] for d in data + bech32_create_checksum(hrp, data)])

XRP_ALPHABET = "rpshnaf39wBUDNEGHJKLM4PQRST7VWXYZ2bcdeCg65jkm8oFqi1tuvAxyz"
def xrp_encode_address(pub_compressed):
    payload = b"\x00" + hash160(pub_compressed)
    raw = payload + sha256(sha256(payload))[:4]
    num = int.from_bytes(raw, "big"); chars = []
    while num > 0:
        num, rem = divmod(num, 58); chars.append(XRP_ALPHABET[rem])
    for b in raw:
        if b == 0: chars.append(XRP_ALPHABET[0])
        else: break
    return "".join(reversed(chars))

def generate_seed_and_addresses():
    mnemonic = Mnemonic("english").generate(strength=128)
    seed = Mnemonic.to_seed(mnemonic, passphrase="")
    evm_priv = derive_secp256k1(seed, [44 + HARDENED, 60 + HARDENED, 0 + HARDENED, 0, 0])
    evm_addr = "0x" + keccak256(SigningKey.from_string(evm_priv, curve=SECP256k1).verifying_key.to_string("uncompressed"))[-20:].hex()
    btc_priv = derive_secp256k1(seed, [84 + HARDENED, 0 + HARDENED, 0 + HARDENED, 0, 0])
    btc_addr = encode_segwit("bc", 0, hash160(priv_to_comp_pub(btc_priv)))
    trx_priv = derive_secp256k1(seed, [44 + HARDENED, 195 + HARDENED, 0 + HARDENED, 0, 0])
    trx_addr = b58check_encode(b"\x41" + keccak256(SigningKey.from_string(trx_priv, curve=SECP256k1).verifying_key.to_string("uncompressed"))[-20:])
    sol_addr = derive_sol_pubkey(seed)
    doge_priv = derive_secp256k1(seed, [44 + HARDENED, 3 + HARDENED, 0 + HARDENED, 0, 0])
    doge_addr = b58check_encode(b"\x1e" + hash160(priv_to_comp_pub(doge_priv)))
    ltc_priv = derive_secp256k1(seed, [84 + HARDENED, 2 + HARDENED, 0 + HARDENED, 0, 0])
    ltc_addr = encode_segwit("ltc", 0, hash160(priv_to_comp_pub(ltc_priv)))
    xrp_priv = derive_secp256k1(seed, [44 + HARDENED, 144 + HARDENED, 0 + HARDENED, 0, 0])
    xrp_addr = xrp_encode_address(priv_to_comp_pub(xrp_priv))
    return mnemonic, {"ETH": evm_addr, "USDT": evm_addr, "BTC": btc_addr, "TRX": trx_addr, "SOL": sol_addr, "DOGE": doge_addr, "LTC": ltc_addr, "XRP": xrp_addr}

def _eth_rpc(method, params):
    for u in ETH_RPCS:
        try:
            r = requests.post(u, json={"jsonrpc":"2.0","id":1,"method":method,"params":params}, timeout=TIMEOUT)
            r.raise_for_status(); d = r.json()
            if "result" in d: return d["result"]
        except Exception: pass
    return "0x0"

def get_eth_balance(addr): return int(_eth_rpc("eth_getBalance", [addr, "latest"]), 16) / 1e18
def get_usdt_balance(addr):
    return int(_eth_rpc("eth_call", [{"to": USDT_CONTRACT, "data": "0x70a08231" + addr.lower().replace("0x","").rjust(64,"0")}, "latest"]), 16) / 1e6
def get_btc_balance(addr):
    r = requests.get(f"https://blockstream.info/api/address/{addr}", timeout=TIMEOUT); r.raise_for_status()
    d = r.json().get("chain_stats", {})
    return (d.get("funded_txo_sum", 0) - d.get("spent_txo_sum", 0)) / 1e8
def get_trx_balance(addr):
    r = requests.get(f"https://api.trongrid.io/v1/accounts/{addr}", timeout=TIMEOUT); r.raise_for_status()
    data = r.json().get("data", [])
    return (float(data[0].get("balance", 0) or 0) / 1e6) if data else 0.0
def get_sol_balance(addr):
    r = requests.post("https://api.mainnet-beta.solana.com", json={"jsonrpc":"2.0","id":1,"method":"getBalance","params":[addr]}, timeout=TIMEOUT); r.raise_for_status()
    return float(r.json().get("result", {}).get("value", 0) or 0) / 1e9
def get_doge_balance(addr):
    r = requests.get(f"https://dogechain.info/api/v1/address/balance/{addr}", timeout=TIMEOUT); r.raise_for_status()
    return float(r.json().get("balance", 0) or 0)
def get_ltc_balance(addr):
    r = requests.get(f"https://litecoinspace.org/api/address/{addr}", timeout=TIMEOUT); r.raise_for_status()
    d = r.json().get("chain_stats", {})
    return (d.get("funded_txo_sum", 0) - d.get("spent_txo_sum", 0)) / 1e8
def get_xrp_balance(addr):
    r = requests.post("https://s1.ripple.com:51234/", json={"method":"account_info","params":[{"account":addr,"ledger_index":"validated"}]}, timeout=TIMEOUT); r.raise_for_status()
    res = r.json().get("result", {})
    if res.get("error") == "actNotFound": return 0.0
    return float(res.get("account_data", {}).get("Balance", 0) or 0) / 1e6

CHECKERS = {"ETH":get_eth_balance,"USDT":get_usdt_balance,"BTC":get_btc_balance,"TRX":get_trx_balance,"SOL":get_sol_balance,"DOGE":get_doge_balance,"LTC":get_ltc_balance,"XRP":get_xrp_balance}

class KeyCheckerUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kwargs)
        self.auto = False
        self.scan_count = 0
        self.current_seed = ""
        self.current_addrs = {}

        self.add_widget(Label(text="KeyChecker Pro", size_hint_y=None, height=40, bold=True))

        self.hits_label = Label(text="Henüz bakiye bulunamadı", size_hint_y=None, height=120)
        self.add_widget(self.hits_label)

        self.seed_label = Label(text="Seed: Henüz üretilmedi...", size_hint_y=None, height=70)
        self.add_widget(self.seed_label)

        btn_row = BoxLayout(size_hint_y=None, height=50, spacing=8)
        btn_gen = Button(text="ÜRET")
        btn_gen.bind(on_press=lambda *_: self.generate_action())
        btn_scan = Button(text="TARA")
        btn_scan.bind(on_press=lambda *_: self.scan_action(False))
        self.btn_auto = Button(text="AUTO: KAPALI")
        self.btn_auto.bind(on_press=lambda *_: self.toggle_auto())
        btn_row.add_widget(btn_gen)
        btn_row.add_widget(btn_scan)
        btn_row.add_widget(self.btn_auto)
        self.add_widget(btn_row)

        self.log_label = Label(text="Hazır.", size_hint_y=None, halign="left", valign="top")
        self.log_label.bind(texture_size=lambda inst, val: setattr(inst, "height", val[1] + 20))
        scroll = ScrollView()
        scroll.add_widget(self.log_label)
        self.add_widget(scroll)

        threading.Thread(target=self.auto_loop, daemon=True).start()

    def set_text(self, target, txt):
        Clock.schedule_once(lambda *_: setattr(target, "text", txt))

    def generate_action(self):
        self.current_seed, self.current_addrs = generate_seed_and_addresses()
        self.set_text(self.seed_label, f"Seed: {self.current_seed}")
        self.set_text(self.log_label, "Yeni seed üretildi. TARA butonuna basın.")

    def scan_action(self, gen_new=True):
        threading.Thread(target=self._do_scan, args=(gen_new,), daemon=True).start()

    def _do_scan(self, gen_new):
        if gen_new or not self.current_seed:
            self.current_seed, self.current_addrs = generate_seed_and_addresses()
            self.set_text(self.seed_label, f"Seed: {self.current_seed}")
        self.scan_count += 1
        lines = [f"--- Kontrol #{self.scan_count} ---"]
        found = []
        for coin, addr in self.current_addrs.items():
            try:
                bal = CHECKERS[coin](addr)
                if bal > 0:
                    fmt = f"{bal:.6f}" if coin == "USDT" else f"{bal:.8f}"
                    found.append(f"{coin}: {fmt}")
                    lines.append(f"BULUNDU {coin}: {fmt}")
                else:
                    lines.append(f"{coin}: 0")
            except Exception:
                lines.append(f"{coin}: Hata/Limit")
            self.set_text(self.log_label, "\n".join(lines))
            time.sleep(0.7)

        if found:
            hit_txt = f"BULUNDU!\n{self.current_seed}\n" + "\n".join(found)
            self.set_text(self.hits_label, hit_txt)
            with open("bulunanlar.txt", "a", encoding="utf-8") as f:
                f.write(f"SEED: {self.current_seed}\n" + "\n".join(found) + "\n" + "-"*40 + "\n")

    def toggle_auto(self):
        self.auto = not self.auto
        self.set_text(self.btn_auto, "AUTO: ÇALIŞIYOR" if self.auto else "AUTO: KAPALI")

    def auto_loop(self):
        while True:
            if self.auto:
                self._do_scan(True)
                time.sleep(0.5)
            else:
                time.sleep(0.4)

class KeyCheckerApp(App):
    def build(self):
        return KeyCheckerUI()

if __name__ == "__main__":
    KeyCheckerApp().run()
