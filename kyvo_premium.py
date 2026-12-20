"""KYVØ PREMIUM v1.0 - advanced Windows tweaks (license key required, single file, no extra packages)."""
import os
import io
import re
import sys
import csv
import json
import math
import time
import glob
import queue
import random
import shutil
import ctypes
import hashlib
import platform
import threading
import subprocess
import webbrowser
import urllib.request
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox

try:
    import winreg
except ImportError:  # lets the file be opened on non-Windows without crashing
    winreg = None

VERSION = "1.0"
PAYPAL_URL = "https://www.paypal.com/ncp/payment/TQYJ9UVJ5938Y"
TIKTOK_URL = "https://www.tiktok.com/@coach.kyvofn"
TIKTOK_HANDLE = "@coach.kyvofn"
# Optional online lists (plain text, one SHA-256 per line). Lets you add/revoke keys without rebuilding the app.
EXTRA_URL = "https://raw.githubusercontent.com/wf256zdk7g-svg/KYVO-PREMIUM/main/licenses_extra.txt"
REVOKED_URL = "https://raw.githubusercontent.com/wf256zdk7g-svg/KYVO-PREMIUM/main/revoked.txt"

# ---------- look ----------
BG = "#0a0a0a"
CARD = "#141414"
CARD_HI = "#1b1b1b"
RED = "#b3122b"
RED_HOVER = "#e01e3f"
DARKRED = "#3a0a12"
GRID = "#1a0b0f"
GREY = "#2a2a2a"
GREY_HOVER = "#3a3a3a"
FG = "#eaeaea"
SOFT = "#b8b8b8"
MUTED = "#8a8a8a"
FONT = "Segoe UI"
RISK_COL = {"low": "#4caf72", "medium": "#e0a030", "high": "#ff4040"}

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "KyvoPremium")
STATE_FILE = os.path.join(APP_DIR, "state.json")
LICENSE_FILE = os.path.join(APP_DIR, "license.json")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
NEED_ADMIN = "This tweak needs administrator rights. Close the app and start it again with 'Run as administrator'."


class TweakError(Exception):
    """Raised by a tweak when it could not be applied; the message is shown in the activity log."""


# ---------- colour + animation helpers ----------
def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(c1, c2, t):
    t = max(0.0, min(1.0, t))
    a, b = hex_rgb(c1), hex_rgb(c2)
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


# ---------- state / small helpers ----------
def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state):
    os.makedirs(APP_DIR, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)


def run(cmd, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW, timeout=timeout)


def ps(script, timeout=120):
    return run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script], timeout)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def mb(n):
    return f"{n / 1024**2:.1f} MB"


class MEMSTATUS(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def windows_name():
    try:
        b = sys.getwindowsversion().build
        return f"Windows {'11' if b >= 22000 else '10'} - build {b}"
    except Exception:
        return platform.platform()


def cpu_name():
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return " ".join(winreg.QueryValueEx(k, "ProcessorNameString")[0].split())
    except Exception:
        return platform.processor() or "Unknown"


def memory_info():
    try:
        m = MEMSTATUS()
        m.dwLength = ctypes.sizeof(MEMSTATUS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return f"{m.ullTotalPhys / 1024**3:.0f} GB - {m.dwMemoryLoad}% used", m.dwMemoryLoad / 100
    except Exception:
        return "Unavailable", 0


def drive_info():
    try:
        d = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        return f"{d.free / 1024**3:.0f} GB free of {d.total / 1024**3:.0f} GB", (d.total - d.free) / d.total
    except Exception:
        return "Unavailable", 0


def _wipe(base):
    freed = 0
    if not base or not os.path.isdir(base):
        return 0
    for root, dirs, files in os.walk(base, topdown=False):
        for f in files:
            p = os.path.join(root, f)
            try:
                size = os.path.getsize(p)
                os.remove(p)
                freed += size
            except Exception:
                pass
        for d in dirs:
            try:
                os.rmdir(os.path.join(root, d))
            except Exception:
                pass
    return freed


# ---------- licence keys ----------
# SHA-256 hashes of the keys in keys.txt (the keys themselves are NOT in this file).
EMBEDDED_HASHES = frozenset("""
f9c65b16a99021d8f3653909e2705b79c622172ebcceae8cfb0189e5420b183b
831fd3ee0a8113c76469280be8d96c5d061396eff19ca7dcfa12a23e24590ae3
2acf98cc33047a1dbb4cca0a834c1ea9ecd6db48b3c4e440daf8f2ec80f78455
f768b9b771eaac6d605de6cfefa6487e526e94bda1b7587eb912a8cb0b4930c5
55098ec83278e6526a5a79c044547a8aa30d6187a5420cfcb9b24426063ae3db
cd9b921f950d5c1e97899299cd7106f9945715715a539fc9d0057dcc5fda48de
4dc08540722efc8ac20dd8aad6d56eeb9d18742385f3c56bd53b96dfa11300ec
83901679708fffaf6aeaf93700110bddde906419ea9b8ff92bc6cb77af26702d
e687d1f83d193f0a37984e9cd285287c13ac319e1ae21a39c3687fa4499ff4a6
297c4464ef392eed25b0f7bf7762607250296764fe3dbe253ff39fef5e642302
368ab34f3095b3b01a89798313e3b1160832bfb055daf98bf0404b27786ee17b
077fa5531af7a607bd823084a55f65dc62bc99aac2a77f8f6238f6a9cc588067
3c68b0c04affb0c53989103b2a2ea3da351f9898351bbda2a7c34c8299789bac
c1e67e60ab53a772d4e4f116a0a7f168999dafe95350a8eb7b230790ed3b81f1
d403a12c3b38026ce1a4cda03b45e5cef10daba1e10a7f9d27b13f3f1b8baf5a
6007706e756e373c69b1b31f1bd0b3cb75c277056dbcdd92c2959a48570ee166
feb90b5cce68c8bcf1a9cfcde491f60de254169513ab5e839226bbb91121b778
702c5494b29291d5d96b73a01d2e8d14ec69b65501d4ec5821fb6624f2a85727
d0fc5cad291f36b0d970c6806d0bfa8ca9dd37f8b756f40c515333fad3a163fc
5a431e059d119c592379954f3046506a833721070189ef738329a3fe7a3e2eb0
f454efc5e81eca2b364cd2bc6f9bf49488973e8060354bb88b8da9fb2e0588ae
e5ab3d6041f2243de46356ca0683c065b7091a02b0c9f8c7f93516ac209eadfa
058994ba7adea3ec8e732f2a7794efc4922069a04f976f6447f7de18ace8d8e5
43c1a6fd5b973fd8a40f456ccefaf9c1436b13bd44cf2c4fb10e912110201f38
32869a798ea6527c805d1d06051eab2c306aa7e7431c11d753dc6aa81e4108d6
b70d50390ce07313f592211befb6b3c195f733a37faa45eb49eda6bc95ae61d6
61fcf41c33d5a70d0b1483ed357fde04bfc8286377ff32055a01b9d532602fee
c15f22628950455aabfd3b3b5c5b13348ec2fee213a83d4ac2f6dbb83e3b4524
5d460e780446f47dfbadeadd55357baf17f7a87c96179265decbdf337a1bb852
520b68668c72a05ceba932c271e0a0789c13f554c37aab213a2d10a633b2dc05
f541f5a42199d767db76e4f583d81bfc2eae1eacd2db0e1ef35205900e0e6cd4
4c933e17c3ef92508605da92c751496dd7f5045d4b0a8a5686a185b8fa785ca8
6b953efb5e70d99d9608f2d5c36b26c86b0e8a67358fc47368abd5cfd34a6178
757fc9679b500d89a5923c5113bbd0d77270cf008975bf0a243af490ad3227f5
a0f40cdd7f8e52ad33a544d406d518669675fd00e4bb0ffc986c390edadb473f
fbd000001c03f5623dd03738114b6b8dde4dd9174c15d8b105504ddfcd5c4a02
4360e4c53350891a379ef02b76a81c0f9ba129a29515ede6c62bb620b30d616f
d666ccba4a97574d90ed09861bffd436f5cc775225a63f62fafac4577bb4cde2
d6bee8908398c8b3269b83706d47677140f196daa4544e1f78ba976aefa1df0e
fa2c86726b53f8e2b5eb270e06c1c648ed2167fcd16f1de5911294f25a57090c
3c666a939e5765992203640ce6222ca91a2fd20d7aa9b0c2c015855fbc2e3b03
0239e4ca014626aa74c8fada657b4093d59b7b45e8b1ed65bd95909f96c85c11
df09be4944a73404c9e029cce2241777b3d829bad20fa56bfed1b558f83f3d61
5909799f5cda0f7190cf66730bb2d95c8a5c86952999e051b3b00a45dbafa054
bb0af431d58b78f69133cd4682a7698961951920859c2dea9cd1b2cfa5de829f
852fad9e6ebe08e202a34bd41104b17c29365878431085220f72b57b1fcc6829
6471997013abe81dab6cc6c15020952c708ab56e94e98b46dedc205c0234df6a
efed58fc7c076252515b066db56474ff197d8cf9b0c2e31f1d6f2b9ba2851860
72897792ce78891880c6ecfa633ceca113f9319e2a5d4f59e1b78b7483bb454c
18fa2e1a914916c468c1ffc2011b03efce29f0bc891b6bd2fa3007bdfbf68227
95b3529cd43fcb39a17b22c88cb111764d38131ec5dda5616d5fa64aec47ed2c
bfea59f1ed32853365b23e84cf7e7db189efd12aba982679250eddc581cf7dea
0eea222ea00a787ca677646a4d1eea7133ceb5896a6ac3782cd518c1dc832ccd
1123ac3b4bf8c06d30ad9795df9e32eaaa62af5f0b8d1a144604e87491014c68
30c23861d22babd17011d909fda3e8a749bdbaaa28ac9dcf6ab104b85c47c748
4d001e20a56441de6ac94d2383073da5be292987c55912a6231ef757d39a4d3f
23a0869bd34fa85feedb67d6d74f0bf3dbc1a2d8828df39e399246a668c6c612
d0c3a6e27fade0d9603d438a57c88272651fee03c39eb542d9226b57580c175a
51ee7da59852904a231b76342618d9317efaffd0d0d265811af33996cf2ceb79
93e67d34fbfbe49da5d8cdad7fd3dfdd89d1be601dfc4e4cb62241d9c6f7e449
45d3137ebcc28f3262dedfffb5d0a2b48bb430081b4f6910ea86c015fb39860d
3f7a6dcbfb6031f89390397192b0c649931fe2fe0a76aaa79359ca6b0c9843ac
193703d8c1e71a169be8c3b94c3c46506b50022f29ecd72596ebebde317ac01a
75db9c240dbb9d214629ad28ab0de377d08164cb2b3f604bf43afb125149f228
590916b97484cbfb6a185cfc2514173dfd0fe19ed6f344cd235c3e0dbf00fcbb
f2430d340ddade9a49fa84c3d3242f82b51cab107636f3be33e1a62ebe494d26
b611d873ec58aa1d5479a448d1835e8ad8d19fbf39705bc3f9f8331b83361761
8a146571d08e03a7bd87dfa752040aa6cfcb616f38c2c0feeddc0d15b1535dd1
00c3629d84df1d853fcc02bdb538f0e674b3d7f0f2ab93bac3b4fb60713eff47
93bf95e4001fd6d18b9695bfeb08388e085b6d022b967a1c393428f58476093f
9d273d6ee7306e0346455725fdc47ff2f806c84bb4455f2a83bcc73d9613c3b1
83ae2f23849e6e3c5d00a4dffbf695b8fefe9072933ba6a83c07de6be6379592
8a97de2daba740c367057c8ab102d8b769d92acdf163fe892a3ed82753789890
9fd76496ea6aca068a1f115241725f4bcb603257094080a1e78010a25d06b558
9464130ab7a1f8cf45d4d0bd149dc82052c681e926ce921bcb80f2c5a0cb2ff5
0447e5db1a85021eeffc5c242b001e9a10b6badbdb43c278be791737facaa14c
a7b668eb3669c9c2db73c94bd2ba4988dffa00d6e7d4b12598724ef228776afd
4370bcb2c2745bb5b671e12ca59023a52950b00d4aee94be5bdce51333494036
35507a075753b27b30397867c28517900650084d961f1ca56ac2511d02fb808c
2ebf5e8bcc2ab05a47161a5091b6f57dc49b1a574b8a0a568edac3fbab1ca0d4
a456860897bc1750c6b5a7a608e062529b2f0acf7155f4e173bfd2c639a6c065
6705cb9f65eab5f9c0a1bb1d9922a273a16dd30d63d3cb168f0584829d046a63
f4f0f1cd21466c9f43823fbcf4af268a89fc8ecdb8e702e42e72c9bfabb5cb3d
ff8ca6e2078af9ef9bc248a471214f84e182189a355972c2116d70af23017175
31bf9d085c3754985bd7531b1fcf94aac08f0444c146ae0adc2546094a8b5844
8a78150158bc529c672e4729fda99f000b7e772e353a532379621c5eda47c646
0cf9667f9cc17e6363887b8ef14fadcbaa6f48ed3d28ca271a69d947b32f306e
7f889cdb4f8e4fa40e70fc15366bcf50e40cf2b91284d1fea9cbe77af84e85f4
3c3762e1460570905db8e4fb60a3ab51429e9e73d0880670bbda62d79a349108
2aa383e9159b7698b3c650713fbcd1505cf0e93d223e801aba8caa0f0055edcb
9be23d2707fe98921dd9bd78981ec64d9e85dabe93360beb2d73e3661ecb3aa1
739781c57a377fc30ece115e10a438e2d1e6cc056e0c87e43d674fac61578785
613b6e8c760b2a5de50f2ee355f61b9a2051457d69ba2679e1c236b9d70eb4a0
ad56013d7e3155eb2962200ebb31e1f40e2d01055c4ffc3e0c8805118191b0b5
696b93dd5e247203597e492468e5ed6e4f9a484784df84232c2bd3d6acfc719b
442cca1a30b4a5ccf752b871cba01ea989657836674f9bdc73238fdfe1b3f445
3e63bb815a1b974ccec3ac4b09e7efa5476263ae3f128f05cddd4536edf6d997
5269001dae3d58a62fc1ff43235a2b0eb753929613f6f5f0cc9326493254d6c1
a7d673d86e4e6af6a036ca4290422931f10ea21c3852e75f8973e0fd16018fc0
478313f0c41efdd1fe92d90de8d5594a723c81926bf7f5b1a083e2ccc0c271f7
9b9e120aace334e2e03d56ed37cb3010a6a5d9efa98074c31078deeac5dfc9a6
e20f65314c0215452c6ab5c7e3665462c82b4d154587251e42d78e4cba9faab0
0e4f0c3ada1a26a6ab143f731068e5d74fe7fa81d25b662c30718e8f94c60cb8
15875edbc4b5fe2c678a3cfd5a3bc2a8c5381064f65a233cbaed4a97ca355eff
2710223af56a6a3aad8ce97b3c9caf5b2d0448ed9423e7a8f32384e5b35fb8a4
fc4813edcd6485fc01aa788d9b3f4d6cb593b3a25f7f7b437523913a12e1665c
6ab788f2118a95588747d6537b1516982f31f3f03bc7945fe3888a5f582b4a50
036f66a0ae7c4efa3c8231e90ede5f782749b9c618bc3afe7aa6d44a006e4345
efc4126d5a50fedf72808f7a46409f4153fb704e70f485a62f711a5f707f7a8b
3e86aa71c3d0daf4bebb1388ed3db9c7f4af53fb0dff03cc4121d084583e45d8
d3416546b70f40309c1839d460becfe7e2e22acdf2546c79ca87d80ca6306348
3dad2ea00dac3497354d0e395316ae0ca272ec0ad245a21a9d9ebc7f8bff9ddb
ef05fff248357cbb7e8d72f488cc733072927298fcc0f9fb8e29a61e8831b294
e59ba932d6bdfa3da194793ba7e6c9b3353a91069979f6a31e5921e8870cd97c
8f51235bd22b0ab3a8bf5274216353d9b8ca012a1356b10d8862051d32097d0c
22884617be797d86fae4bbfa5f6f5c7e0a57b00ff7846836ccf3ab18390d59c2
ed3b247edbba337f7184e07790667a4f2e00390be66682c5097172aafab41648
b6475c56ea029a41615ce6c6a674aa5f1ec48fc820b7d727359364745ba7bae1
e1904a644bb1ff4abb786f7b81c0b364e584dcf12dc23b22ce5e11849243a2a5
0b3054a6afa7a150323690c64e00f5fa833b5fd91199448caf57b55f00bfafa0
4aadbc0d73e094a43e0e74352d1cd2314958411815fc575830df8bc8e39553c2
d1be638702a8d5018861b58e2014a38f54efe6a0e3a0ddf37b7e17a09aec19b6
5f62a9de27859d440866342ce0240bdf88a0dd482d333a09a21b0c9d7025b6ba
971075ddce0ecd516a913e93305c5f5e0518a96b8459593fdcc2c1acbdc81366
6c57355b4c2b71946f6583dfeb35edb252cf58cb580a47692e2d343c9644b1d0
4f0625a8d045b23f4f4f83a3de504644e646b3a04ea311fd03486243a2aa0b88
bc350ea821c155e0d4b0f550a4babbabef7a151ddc627fdc1081f8ab501a6e40
587f62a084e5cd63e27ebaa6c107cf1f7231477b0eb7a9f014439b1e87f90e23
4c042068344acb6f1418fc735d5be8e668e9228c146af9c840042103ea46cd1c
20412e6be901f0962c8a25e69b8dc1bc15d08845251d18f3b64bf975f432085a
374263adb23b7fcc6d0c8b217c370e03a8f332ba05acb6d60ccc45ccdda58d34
ed883c21cb9dbfc01edb29fb9495b1f73099f3f89f94d0499e3e2784ed45b0ce
1c9dffe0821069f2de1a049acf1d6055043b7bdbea52030f5537d98cfbdbfbf6
b1383c3031bb86712fa2bd16cd815ea52ed14d3e0195770510a100761d50c920
83f52e174d5616a91588a4ac7628fd88d6f5bc1956b561693f7be669cbee54e9
20480239ab8ccfbc127c6702e8630deb265b75ebb1e9ca9b0d7e530dbbab1734
8c85817e0ca6cf2d1e7c206324ca384d251f02f9b5eef8135e821664c61320a6
3a0cf3e96af87b4702d2bd3eb65c7095c93c2453f9f9c6e807418122db79da3a
9bc7ea61d4552d36e14ad43dc1c0d49fb7ff9d2de18b46b749edcb31deb015d2
c12b97333c2a99bb16c0977cd9997fa88967fc65b952c1e5d5f33718250eda4c
b3ca60d6b8cb4ad5d0a9c2463c9959f818eb6ee435a1ed8dc4bde90ffd8dcf35
f5ebf1634b123c43c8eb2f07db1d2b80b03f4b8d09fab0a42c1b0f4ad189c42a
ca38a0dc3757bc60738e0bcd812cdfe7f5e96af6c364963e8d431ab577e1ba5d
ab584f9dd7c9845dc31e83a3c82b1f3cc035dcaed6fddc7a789f264882e8c149
fa8a51558bde4779b8cacc9feba4f349280f2bad0c0e16c5bab63a56338d554f
7644c616db00496ce6ab6141093654fdec66cd77022b64906c2a615d8947c4d5
4695f609b41c0e42d7a0f0a13f7eb6bf1f08da2b8a34691bd948879d9359d35c
753c1ce4389c183a06f4cb3501ab5c0ca048c45b655cf9e913351b64862cd190
e49f68722556bbf61a618a9764e876e3948cb8b1510f4387e11742d44b181c81
13588838921e91f27937626055ae11e8d10b73aae4775fab3c8d1a765be4241e
5920e141f78047fd3767b81767e1017676795628a1ad4ea07d03090a11440285
fb9f59a61723aa91ec0612e61976d631987b7f0ab9c37a74673c40641529a9f3
b076e3e42947f0018cb3c94dfed6a7cf18796eca3fe12f4d7631442cf039ca84
5c3edb57137d0b634efb1e8dee9e125b3c136783f8a6a4d46d827f3dc5e3c2de
91d3702e452ece754ab8de46c86abea569a2c861e16e774070a9cc44a923d7e6
05de47962416ad0e1f80b5b98b243b8064d5b480ff235cb64b6e3e0449236bd5
7f0816869bb84b9f3645916bece6e970341a47f4eed4a4dd51f6a31d8fb76b0c
75f724d67a828a1d4ae2348c93603bae672d2404da079ecd3638760621915353
09610ee35a7db7a82b010eb8f798008c03f1b1ba2cb1aa6a6465e53ee336b550
be1a0a25f0b0b397de2e3d1093451def2844f8dce22aeadabc2fa63179940653
5e994a3c7b8c3fed5ce78e7886e991a7ffc3ea4a3157ad972ae083eb99f2aadb
ab944dd1c4b86ec3e5464e40e07e58ec9f077fdcb257047503e3ead414a6a0f6
7fa95c2e9ecff70f3fb4e8390d82ea0e3b8479eb454374027c0e4c212dd7e1c7
fcc4ba2aa3edc46847fcc7b02e0b6f3a257c944f02ff15ade6c2341dedec3056
738ba4ae6d9d4aec5d14456e1ea276ea5c452f3ae37d920ee33aa3688e1c8a27
c2db3ac8c00be61b932fc9bcbd6cd3444e2f9292f08d0f3ae65f10016b857c05
d6fe4dc7f3287b704b5a04f64eb60e3241591cda5c720e5ee70fb96565bcbd77
09533a6be0b83e0df31bf95531e4c50ead8c4b83946965c1769b5a71ed26729c
3a1bf0ef4132403adde2226fa776599520da5ae064562affe5864d10481d9e60
fc56a6e6cb2bcf2c19e3a0d58cab8c3c1bca012183334f893f2c4c4d27ad7587
25adcc5763336b8d3e54d27ae3c2a4455358fa54e51297651d1d237e7e307355
6dcd751033fe31500bb4a3d2b6ba490cd1102ff04a43d267989b7590218ebc52
e554a43443aa3bf8c931a63b1f50b42a8dce94590eb1565dc10333b2b65721ed
685dc3a45091e6b5b4339480a879f613804391b363fd35a5f064365aef60ef13
5ef3f62a9761521db8eb5309700f9bc4b086b894b548d2bfef8959f79a52f457
25dbd6dc296e5b6a4125c86dffa5302f70145211c6ce698ffb48ae8cd7a034e3
9a9ee8bdd5aacd27e241deeb2981097e55d71f4a12159a747c07442b6e1d6ea4
1ea2a3fad67570d59c88e9c38fdb50d695058dd3563796225b6d21a766414acd
b815203552496585fc9d7a62859783442332ad290e24b633992caa8ad0c6f245
7b0f492e273fd71f0176f01fd43cbe1b7bf0b1cb90b69c9f53f457492b01ec93
d9578f5095c630627bac0043e2d3fd04ceb0ece7ee6d0e1fd2cf3da8dcd6e2cc
469f503ee693206a94da0e6b037826d90559b787e4f5182690b731b92f41837a
769ce1e5a90c082dfa8e061e28d9eb77a99d6020ffa33a38378212738843599f
472a625d5b2df273dba4ccdfd3e9f52b51dffbea80e267da6ce21938839f899b
acd53f63c22653b600248a3ab4d287f3428382a2f415ef34f5111d827c9a30f7
915d5472e5334603a9b7d9d237b44aabc3e5e1159ac3d7154af93e28aadd0376
069aec16dc77695a6da323a81b9c8e178e749ce14b16b884281f2992eae17082
1316aa7a0dcdb79eb32a27210a27089002ffc7aba8c17bcb6505c4ca1252cdcb
d2c5026455a40f0df0af9b99bf1a2a2ad02250ce546126f0f8a9352710908605
bdf4d26f9f3557ab79b31f05c65282476baadd6959b66dc0f0077770d3f0e577
a06d5a3e56bf9f9228e2c15a4970c1c87b851338d56fd82676c1f20f765e221f
1a800db3a4f85f9ea94ba5385f5d9c50011f1133a8411410ccc31ac1a2984bbb
1507b2505acca31cf30d15aed5eaa2d173e8813f5e0ae1a923153d830716ad22
419c30e7ceb0cbfdfee14c469e445060dc0f5dedd530b1225f4dbb6de531db18
0cda108159db69817ff1b25feb01da8545e17089569c7fc34969837d2ccc9c17
6d6d4e63c1b58ad120c61e4f6ea6e7ceedf8227f935d070d847403d72a2b90a2
f4648202ce86af75ec71de1b555467607cb9d31080bfe1c125f9435650714003
f369dd3d64df7d858926dc9de0422332a5a1aeb104b771d692f34f3f993e389e
088dc0f35587544dba624aab88013812e8ef4799aa10d9a2d583b9727fd5e846
711d03b47bdee18c96e617a4369ab1466e5d614c1b04a56483ca7e2775caf4d3
33faab126ca93115ee749668a6a6fbca306e6d61fa88747d4cbe447d12b43752
579ffd15af0518872907bf5fe970104434852a985e420d64e85f89562f3065f4
d000dd5e37e62866ed3e47cc74ef33988f73d743d2efa2829da04735e6880802
707dda89e4e1fb03941940a647f79d7e0cda39c89b145854bc7624612b417463
0f4f577357ab03b969d9452141b8b2727d7c79e2dc99be28d706046677a7e621
fd8d61be201f974de7547747e13694afa92942c62d9a5a9e547ef1c4e5be9d6c
9e32fc777a01636a2e7779d9a373eeec5ba9caf66738a40145b5a6a9596fd949
93f8ade7b518455f4bfefe826d73181dcb8f867badc0dae24923381912a4e915
89e57e2f785637cbc7bcbd2b03abc9f148d6d32d31b8ed2aa7e9ef5b4b7f1fec
14a35e85a887d7eaae336a402d290ddb7723bda31148fe1d9549623e7fce1f05
89ab6fc92c560d727613a9a93328a6c3f70358fb4335a89176c72659c152a8fb
533d4c86b2531e94fa9f561921ea3f848ba477c36c2c3f7d1678f747aceb9bf0
2785c34bb5f94742f0f12e7473ce21a080ff2fb91239ddf1270a0106a3e270f3
0ad658543584eee418b04982428203a87a0cb138640b0366e66efe921a0284dd
4275ea94e86e5791c25a63c819eb276d14195afe7bcb09083a3f1a768fb43984
1bb37dc4958f79b175105b082c8e16fda0ba7c77375fa84d28bed7a42eb1aac3
14d7c986f7a93623dfedf99305eeb75236315706ec0e29ecf3e38ca163c3f3a6
493ec7ff124fb94c5e85a280ba09d60a5cbeb91f4241e99f6a9bd0f9dccff54f
6fc6aa728769cc2b19e943ce48cfabc1940de226c7586d87cb1a65361ac6457b
16d7992efb5a0b71103a32888cc93e015b2868dd524bc005679c9883255931fc
6e13708d70e87f9c4489f0e7b14c889ac7011d5abe543d0eff0eb6b73a0dc1c0
06b7932910337549801bae4b90c90a6e8a1392b2d118d6dd90b1ee6c014fa681
f92c8f960020a51082787eb8c9ff4f3426c2286803a1d84d2280b5dd39a3df58
594d7b4bde1644247c7498fe350989461c51e0c6a3c79a4e5b4292f38e470661
d4539350a8fe032357c028ff7f602430c87fbe4f65a6ac387fe8e260ac92b451
7a998ed5bd07a2017b352460a8a55866d6dce72898c662d264300e9bf57b263c
be6b782c44ee535979db49bf48d60b39cadbf35cb00b059beee086d8424867f3
c48f7bd353be6ad88b02a13c943281fbcb98ea5b9bc093401f0f3689dcf65fb9
b3b0ffd5ca2ccbdab4798824a0dfa862dcca75385ce46c208f37e4cbc51ea25c
40135042148822c9af9622c45fda93e0b9548ce4c409d11ab7e7208d95d7d946
72a849c784eeba4ebf42e91e6c2b54a8ac02b6ebaad62431eed20710f215ada7
53cf573b97142b864395493f953b072436629ac69f14c4299ee096c1e0d446a2
29dd9de2fd671179fbf2d00378c2d1effaef8b26fcff686e0ac994ccb6c2647b
482d6c110b9507669cab45ccee45308daf655c5f6b196adad8e74b0402ed5b2f
0b8dc1e66b21727cba843995e3c6ac741eb1455453f9b090a20dab1214f016f3
3c7f6ed7a03d3f5eb4672dcb4773a7a3aa49b35578af83f013f4666e31e49bb2
36f70cfec06fa15095685e4737983429721dc4d5def03e11d2b06595aef2a202
8b6ded941a1d123663376afc2aca0a8a1c4a0714a5d56a384671200d3e3e2b1c
134679714286882a2ce5a8a9dded385c9bcfc6cfd8766aff5307c593eed65f9c
5cf90d42df44fd58c1d7e4f40228c74543d86a2baaaa7c3d93f3a12d64e7974d
e689eacf5324282cbc65ee228ef029befdfba83ae864aaba30170d4fc020a9ee
2aac00222864578a14f67ab7e9f3c2e2265290a8489998a283abb200fd3a52d3
908ddb12bd13bdac5e14dce5589edf47f6e91cf1151246564a1ba39c2d920b97
267df320cabb1cc6b7fb571df1a96ac8ebf7859cd871eb6e545a191d5a7ba721
81835f994ad69c48a834c593298aa3c1ee7ce3f02987313953f737f892fe4632
d72cf43056555383ae2a4db5eefefff7dd4721a9588f23dde653ade461242219
3cc27d6247faf0abbe0a636f9b5731911f3776ba391f4ae9d9e923457e20bfa7
99d2c969f9ff5a966885df564d00cfd20bdd0d108b5cafe4b6a8220103ef044a
132bc35492713bddc0290e1f442a53223bff82d47b11c8dc08956d3aeed7bc33
381ecf26fe4c99fa304e31cf0d68bbd3620e9d7176d44e96713ddcab1a809bf3
6b6e781ec0402f988fb49ca8feb2b20e91bc3278105319e719d035e93fef43b9
77444ef5c23d64bea8cfb323355fbda17cf1f6b6b843cb3326a165b8b165b017
7bd69b4c2fdc5546331cdd4c9bb3bf98c740198e3403d3ce5e929e58233812a3
a952857a9827a816c989c7fce356fddfbe6c1ab62fec041406e01e959eafc48f
08398e10e6fa6968c5f44c1df31d277eb32975783dc09c46a1be7d7bfcdfd3e1
086907e6dda73e7375ddfca367bf5c5979b28858d6fe296c0c38da2c569541d5
f0d0ad8c81667af4d2e708cd60256978afc92ac51c92872629e886953e9ec545
da5b10545186e37797bb94cf3f8fd3d2c44d2133cb55400bbdd7250c70fce9cc
dbc6f7587f3ba8e90695acb52ffaaae2d1c15d446d01f3aef1177ba9eb08ae67
1d2daeca656f78203918b1eaf278de042458e8ab4b96e71a0b687fb44161f180
4e104ef1dd221e656ebff7eb121a599f7276adbf8c2ed8020e7072008f62d2a7
73364d64ab7c9f018ad5530fabb3bf527188eb0b9514227932471e0713605096
3cfb214a6a46d7e5b4328e06cbfb351afbf49419997ec27ac5a1d416e7154c9c
8ef54c1ecdb652d24b3d489bd5cdb6a12a9364450ced647cd3d000be105f1870
c5e558b165f134dbf11571c868b6b366625e9298687075bea0e537f19b766a2a
cb2cdd00b6685e7eee4566cb4614192b1a4c3471ba4db33ccd54582ee1971b53
2030d70cc13a4026351cb1cf66656e6499fb1efd851c152cf114ddebcc539070
30a5fd758e16923c2714dae0e27e163f976d3a5e8870ed144a24d7b898988ed8
8f513c774ce1df9e9e7bbd8b84a852ce6b9982515d61cad49e97a7083ef393d2
52a0d205034ddfbc789fcdd176c5b6136266326d699e6a330305329663696c5e
4579bb72953aa0537bfa26ac822b16611b56cd72e4108c1d49f2e12a10c5d69f
bf12893f304d63b0c9617206db7fede5f5316eb564437d147114ada4e4e370f9
eaf70be91a52d0009909544a70fdb55531b10a9b798393cec4bbec3937c1113c
fb441542287bd3476c62d99501228279e76ca307210bfe4a5d6455cbc6d42217
a6def7be6390fe23ab8f52d746af91a87b102ed6f0d5efeb5f65ad3f4f9437ad
f511d6db1b94a04572040115772756a8e2882facccddb20c7f071e72b8ff27a5
70d67f12d504189b615d6488cdb6ef502f777e0a19b9325f95ba16e0b7568c99
1c466af4cd9555df3c1f684c23d257cb18f97be8b81f59113c8f377375a20559
168d7da85f4bfe7a2cb04fd814fffe36fbd6671c5193bfb5a0c372484300ebde
837a37737b5ba8a066951a6a3206b02bb93ab1eed0c9fa7a49cc0ff11a7fc263
317588e089ac611c825680e8211a3443f913ebfdecabce0bba6d529f0a498c13
a3e15ba341fbc7ca649cbef4dacd552398cc1ca1e497e8da6dcabd0c68b19171
7c79a82a91886a1dbf7b0035ce3208c6b905ccc3662ce1d77c1edc33c1004479
388c696211bfd71e185789ff313d5209a1f1063e3ce9e982564fba802611a2ac
a81c75042a03f661c85ab311af902486b83cbf5e963199ea779044bf1cb1565a
66a74f347fd952d8453f15ccd628499ad433d804eba17230fd37ab768a83c117
f761b173121784c19578ae7604bb9912b0d0f5b2cd8156e749c1e160981cf59d
ea6a3a89e5cb2fd6aad849a063f581a7cc5b36905b718407c4678fbadced0925
455e79a6f012b2baee3aa3d243114743d5ef6bcd99a79005e8f77d3b8d0611c2
6c4c22a1791da57f52c30292a9da23d385ea185fd8391e7449b8514783c0b985
238b693a80e249e9f946bc11a54851641cbcfd4bcf2ba6f66985e9ccdf4bfadb
5d701d9e3c249f87e17c502e487d9b0c84329b84533c02de85dc01343c315dcf
56865ed8dd02b2415832e66dde1c6e0f0207777bce661b0ceb4dbaf106d3ccf0
f457fca32ae1db366fcfd33bf4876dbb24b8cf9ec224bac11c788d53492033bc
99ec456e8422f3641de92f0b5c961e0905fdcb6e8016508b516900baf0bed072
9513fddd9622b93c163adbe80231d74bd7fd892bdc5abd36b01f27d296684d75
6a032a1538477537dd6df956aebacf6ed0a023fba7676e2e1cd80e3ddc2926a3
7b98bb5b678a15ec1f5aef2ba8934c51f311122b5349ac6bd4a78420fa850b44
13cb33341dd5886552c534c11589891d6d7210062546f75c6ac9685aed4d9909
61f3a3af26b973524d7ef95b12ca5dc2f1fed1ba4c533e2c14715c4308347c85
""".split())


def norm_key(k):
    return re.sub(r"[^A-Z0-9]", "", str(k).upper())


def key_hash(k):
    return hashlib.sha256(("KYVO-PREMIUM-v1:" + norm_key(k)).encode("utf-8")).hexdigest()


def fetch_list(url):
    """Returns a set of hashes, or None if the list can't be reached."""
    try:
        with urllib.request.urlopen(url, timeout=4) as r:
            lines = r.read().decode("utf-8", "ignore").splitlines()
        return {l.strip().lower() for l in lines if re.fullmatch(r"[0-9a-fA-F]{64}", l.strip())}
    except Exception:
        return None


def check_key(key):
    """Returns (ok, message). Offline use is fine for keys built into the app."""
    n = norm_key(key)
    if len(n) != 20 or not n.startswith("KYVO"):
        return False, "That doesn't look like a KYVØ key. Keys look like KYVO-XXXX-XXXX-XXXX-XXXX."
    h = key_hash(n)
    valid = h in EMBEDDED_HASHES
    if not valid:
        extra = fetch_list(EXTRA_URL)
        if extra is None:
            return False, "Couldn't reach the license server. Check your internet and try again."
        valid = h in extra
    if not valid:
        return False, "That key isn't valid. Check for typos or contact support."
    revoked = fetch_list(REVOKED_URL)
    if revoked and h in revoked:
        return False, "This key has been disabled. Contact support."
    return True, "Key accepted."


def saved_key():
    try:
        with open(LICENSE_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("key")
    except Exception:
        return None


def save_key(key):
    os.makedirs(APP_DIR, exist_ok=True)
    with open(LICENSE_FILE, "w", encoding="utf-8") as f:
        json.dump({"key": norm_key(key)}, f)


def forget_key():
    try:
        os.remove(LICENSE_FILE)
    except OSError:
        pass


def pretty_key(k):
    n = norm_key(k)
    return "-".join([n[:4]] + [n[i:i + 4] for i in range(4, len(n), 4)])


# ---------- registry engine (remembers ORIGINAL values so every tweak can be undone) ----------
HIVES = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER} if winreg else {}
DWORD = winreg.REG_DWORD if winreg else 4
SZ = winreg.REG_SZ if winreg else 1


def _wow(h):
    return winreg.KEY_WOW64_64KEY if h == "HKLM" else 0


def rread(h, path, name):
    try:
        with winreg.OpenKey(HIVES[h], path, 0, winreg.KEY_READ | _wow(h)) as k:
            v, t = winreg.QueryValueEx(k, name)
            return [v, t]
    except OSError:
        return None


def rwrite(h, path, name, value, typ):
    with winreg.CreateKeyEx(HIVES[h], path, 0, winreg.KEY_WRITE | _wow(h)) as k:
        winreg.SetValueEx(k, name, 0, typ, value)


def rdel(h, path, name):
    try:
        with winreg.OpenKey(HIVES[h], path, 0, winreg.KEY_SET_VALUE | _wow(h)) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass


def reg_apply(key, entries):
    """entries: (hive, path, name, value, type). Originals are saved only the first time."""
    state = load_state()
    if key not in state:
        state[key] = [[h, p, n, rread(h, p, n)] for h, p, n, _, _ in entries]
        save_state(state)
    for h, p, n, v, t in entries:
        rwrite(h, p, n, v, t)


def reg_undo(key):
    state = load_state()
    saved = state.get(key)
    if saved is None:
        raise TweakError("Nothing to undo yet.")
    for h, p, n, prev in saved:
        if prev is None:
            rdel(h, p, n)
        else:
            rwrite(h, p, n, prev[0], prev[1])
    state.pop(key, None)
    save_state(state)


# ---------- services ----------
SVC_KEY = r"SYSTEM\CurrentControlSet\Services"
START_MODE = {0: "boot", 1: "system", 2: "auto", 3: "demand", 4: "disabled"}


def svc_running(name):
    return "RUNNING" in run(["sc", "query", name]).stdout.upper()


def svc_disable(key, names):
    state = load_state()
    if key not in state:
        orig = {}
        for n in names:
            start = rread("HKLM", f"{SVC_KEY}\\{n}", "Start")
            if start is None:
                continue  # service doesn't exist on this PC
            delayed = rread("HKLM", f"{SVC_KEY}\\{n}", "DelayedAutostart")
            orig[n] = {"start": start[0], "delayed": bool(delayed and delayed[0]), "running": svc_running(n)}
        state[key] = orig
        save_state(state)
    for n in state[key]:
        run(["sc", "config", n, "start=", "disabled"])
        run(["sc", "stop", n])


def svc_restore(key):
    state = load_state()
    saved = state.get(key)
    if saved is None:
        raise TweakError("Nothing to undo yet.")
    for n, o in saved.items():
        mode = START_MODE.get(o["start"], "demand")
        if o["start"] == 2 and o["delayed"]:
            mode = "delayed-auto"
        run(["sc", "config", n, "start=", mode])
        if o["running"]:
            run(["sc", "start", n])
    state.pop(key, None)
    save_state(state)


# ---------- scheduled tasks ----------
def tasks_disable(key, tasks):
    state = load_state()
    if key not in state:
        orig = {}
        for t in tasks:
            r = run(["schtasks", "/query", "/tn", t, "/fo", "csv", "/nh"])
            rows = list(csv.reader(io.StringIO(r.stdout)))
            if r.returncode == 0 and rows and len(rows[0]) >= 3:
                orig[t] = rows[0][2].strip().lower() != "disabled"
        state[key] = orig
        save_state(state)
    for t, was_enabled in state[key].items():
        if was_enabled:
            run(["schtasks", "/change", "/tn", t, "/disable"])


def tasks_restore(key):
    state = load_state()
    saved = state.get(key)
    if saved is None:
        raise TweakError("Nothing to undo yet.")
    for t, was_enabled in saved.items():
        if was_enabled:
            run(["schtasks", "/change", "/tn", t, "/enable"])
    state.pop(key, None)
    save_state(state)


# ---------- power settings ----------
SUB_PROC = "54533251-82be-4824-96c1-47b60b740d00"
CPMINCORES = "0cc5b647-c1df-4637-891a-dec35c318583"
PROCTHROTTLEMIN = "893dee8e-2bef-41e0-89c6-b55d0929964c"
SUB_USB = "2a737441-1930-4402-8d77-b2bebba308a3"
USBSUSPEND = "48e6b7a6-50f5-4782-a5d4-53bb8f07e226"
ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"


def pc_get(sub, setting):
    """Current plugged-in (AC) value of a power setting in the active plan. Language independent."""
    out = run(["powercfg", "/query", "SCHEME_CURRENT", sub, setting]).stdout
    vals = re.findall(r"0x[0-9a-fA-F]{8}", out)
    return int(vals[-2], 16) if len(vals) >= 2 else None


def pc_set(sub, setting, value):
    run(["powercfg", "/setacvalueindex", "SCHEME_CURRENT", sub, setting, str(value)])


def pc_apply(key, items):
    state = load_state()
    if key not in state:
        state[key] = [[s, g, pc_get(s, g)] for s, g, _ in items]
        save_state(state)
    for s, g, v in items:
        pc_set(s, g, v)
    run(["powercfg", "/setactive", "SCHEME_CURRENT"])


def pc_undo(key):
    state = load_state()
    saved = state.get(key)
    if saved is None:
        raise TweakError("Nothing to undo yet.")
    for s, g, prev in saved:
        if prev is not None:
            pc_set(s, g, prev)
    run(["powercfg", "/setactive", "SCHEME_CURRENT"])
    state.pop(key, None)
    save_state(state)


def parse_plans(text):
    plans = []
    for m in re.finditer(r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})\s+\((.+?)\)(\s*\*)?", text):
        plans.append((m.group(1).lower(), m.group(2), bool(m.group(3))))
    return plans


def active_plan():
    out = run(["powercfg", "/getactivescheme"]).stdout
    m = re.search(r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})", out)
    return m.group(1).lower() if m else None


# ---------- the premium tweaks ----------
SYSPROF = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"


def t_ultimate_apply():
    plans = parse_plans(run(["powercfg", "/list"]).stdout)
    guid = next((g for g, n, _ in plans if "ultimate" in n.lower()), None)
    if not guid:
        made = parse_plans(run(["powercfg", "/duplicatescheme", ULTIMATE]).stdout)
        guid = made[0][0] if made else None
    if not guid:
        raise TweakError("Windows doesn't allow the Ultimate Performance plan on this PC. Nothing was changed.")
    state = load_state()
    prev = active_plan()
    if "ultimate_prev" not in state and prev and prev != guid:
        state["ultimate_prev"] = prev
        save_state(state)
    if run(["powercfg", "/setactive", guid]).returncode != 0:
        raise TweakError("Couldn't switch to the Ultimate Performance plan.")


def t_ultimate_undo():
    state = load_state()
    prev = state.get("ultimate_prev")
    if not prev:
        raise TweakError("Nothing to undo yet.")
    run(["powercfg", "/setactive", prev])
    state.pop("ultimate_prev", None)
    save_state(state)


def t_memcomp_apply():
    state = load_state()
    if "memcomp_prev" not in state:
        r = ps("(Get-MMAgent).MemoryCompression")
        state["memcomp_prev"] = r.stdout.strip().lower() == "true"
        save_state(state)
    r = ps("Disable-MMAgent -MemoryCompression")
    if r.returncode != 0:
        raise TweakError("Windows refused to change memory compression: " + (r.stderr or r.stdout).strip()[:120])


def t_memcomp_undo():
    state = load_state()
    if "memcomp_prev" not in state:
        raise TweakError("Nothing to undo yet.")
    if state["memcomp_prev"]:
        ps("Enable-MMAgent -MemoryCompression")
    state.pop("memcomp_prev", None)
    save_state(state)


def nagle_entries():
    base = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
    entries = []
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
        i = 0
        while True:
            try:
                name = winreg.EnumKey(k, i)
            except OSError:
                break
            i += 1
            for n in ("TcpAckFrequency", "TCPNoDelay"):
                entries.append(("HKLM", base + "\\" + name, n, 1, DWORD))
    return entries


def t_dns_apply():
    state = load_state()
    if "dns_prev" not in state:
        r = ps("Get-NetAdapter | Where-Object Status -eq 'Up' | ForEach-Object { "
               "[pscustomobject]@{i=$_.ifIndex; d=@((Get-DnsClientServerAddress -InterfaceIndex $_.ifIndex "
               "-AddressFamily IPv4).ServerAddresses)} } | ConvertTo-Json -Compress")
        try:
            data = json.loads(r.stdout) if r.stdout.strip() else []
        except ValueError:
            data = []
        if isinstance(data, dict):
            data = [data]
        prev = []
        for a in data:
            d = a.get("d") or []
            prev.append({"i": a["i"], "d": [d] if isinstance(d, str) else list(d)})
        state["dns_prev"] = prev
        save_state(state)
    if not state["dns_prev"]:
        raise TweakError("No active network adapter found, so nothing was changed.")
    for a in state["dns_prev"]:
        ps(f"Set-DnsClientServerAddress -InterfaceIndex {int(a['i'])} -ServerAddresses ('1.1.1.1','1.0.0.1')")
    run(["ipconfig", "/flushdns"])


def t_dns_undo():
    state = load_state()
    prev = state.get("dns_prev")
    if prev is None:
        raise TweakError("Nothing to undo yet.")
    for a in prev:
        if a["d"]:
            addrs = ",".join(f"'{x}'" for x in a["d"])
            ps(f"Set-DnsClientServerAddress -InterfaceIndex {int(a['i'])} -ServerAddresses ({addrs})")
        else:
            ps(f"Set-DnsClientServerAddress -InterfaceIndex {int(a['i'])} -ResetServerAddresses")
    run(["ipconfig", "/flushdns"])
    state.pop("dns_prev", None)
    save_state(state)


TEL_TASKS = [
    r"\Microsoft\Windows\Application Experience\Microsoft Compatibility Appraiser",
    r"\Microsoft\Windows\Application Experience\ProgramDataUpdater",
    r"\Microsoft\Windows\Customer Experience Improvement Program\Consolidator",
    r"\Microsoft\Windows\Customer Experience Improvement Program\UsbCeip",
]


def t_tel_apply():
    reg_apply("tel_reg", [("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", 0, DWORD)])
    svc_disable("tel_svc", ["DiagTrack", "dmwappushservice"])
    tasks_disable("tel_tasks", TEL_TASKS)


def t_tel_undo():
    reg_undo("tel_reg")
    svc_restore("tel_svc")
    tasks_restore("tel_tasks")


def t_compclean():
    drive = os.environ.get("SystemDrive", "C:") + "\\"
    before = shutil.disk_usage(drive).free
    r = run(["Dism.exe", "/Online", "/Cleanup-Image", "/StartComponentCleanup"], timeout=3600)
    if r.returncode != 0:
        raise TweakError("DISM reported a problem: " + (r.stdout or r.stderr).strip()[-150:])
    freed = max(0, shutil.disk_usage(drive).free - before)
    return f"Windows component store cleaned. Freed about {freed / 1024**3:.2f} GB."


def t_shader():
    local = os.environ.get("LOCALAPPDATA", "")
    pdata = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    paths = [os.path.join(local, "D3DSCache"), os.path.join(local, "NVIDIA", "DXCache"),
             os.path.join(local, "NVIDIA", "GLCache"), os.path.join(local, "AMD", "DxCache"),
             os.path.join(local, "AMD", "DxcCache"), os.path.join(local, "AMD", "GLCache"),
             os.path.join(pdata, "NVIDIA Corporation", "NV_Cache")]
    freed = sum(_wipe(p) for p in paths)
    return f"Cleared {mb(freed)} of shader caches. Games rebuild them the first time you launch them."


def create_restore_point():
    if not is_admin():
        raise TweakError(NEED_ADMIN)
    r = ps('Checkpoint-Computer -Description "KYVO Premium restore point" -RestorePointType MODIFY_SETTINGS '
           '-ErrorAction Stop', timeout=300)
    if r.returncode != 0:
        raise TweakError("Couldn't create a restore point. System Protection may be off for your drive, or Windows "
                         "only allows one per 24 hours.")
    return "Restore point created. You can roll back from Windows' System Restore if anything goes wrong."


def T(tid, cat, name, risk, does, risk_note, apply, undo=None, reboot=False, done="Applied.", undone="Restored."):
    return {"id": tid, "cat": cat, "name": name, "risk": risk, "does": does, "risk_note": risk_note,
            "apply": apply, "undo": undo, "reboot": reboot, "done": done, "undone": undone}


def regpair(key, entries):
    return (lambda: reg_apply(key, entries), lambda: reg_undo(key))


PERF, NET, SVC, CLEAN = "Performance", "Network", "Services & privacy", "Cleanup"

PREMIUM_TWEAKS = [
    T("ultimate", PERF, "Ultimate Performance power plan", "medium",
      "Adds and switches to Windows' hidden Ultimate Performance plan, which keeps your CPU awake at all times to "
      "remove tiny wake-up delays.",
      "Uses more power and runs warmer. Not recommended for laptops on battery.",
      t_ultimate_apply, t_ultimate_undo, done="Ultimate Performance plan is active.", undone="Previous power plan restored."),
    T("cpu_ready", PERF, "CPU always ready (no core parking)", "medium",
      "Stops Windows parking (sleeping) CPU cores and sets the minimum processor state to 100% while plugged in.",
      "Your CPU stays at full speed even when idle, so expect more power use, heat and fan noise.",
      lambda: pc_apply("cpu_ready", [(SUB_PROC, CPMINCORES, 100), (SUB_PROC, PROCTHROTTLEMIN, 100)]),
      lambda: pc_undo("cpu_ready"), done="Core parking is off and the minimum CPU state is 100% (plugged in).",
      undone="CPU power settings restored."),
    T("prio", PERF, "Foreground priority boost", "low",
      "Sets Win32PrioritySeparation to 0x26 so the program in front (your game) gets a bigger share of CPU time "
      "than background programs.",
      "Background jobs like downloads or renders run a little slower while you game. The effect is small.",
      *regpair("prio", [("HKLM", r"SYSTEM\CurrentControlSet\Control\PriorityControl", "Win32PrioritySeparation", 38, DWORD)]),
      done="Foreground priority boost set.", undone="Priority setting restored."),
    T("mmcss", PERF, "Game scheduling priority", "low",
      "Sets SystemResponsiveness to 0, turns off Windows' network throttling and raises the 'Games' task priority "
      "(GPU priority 8, priority 6, scheduling High).",
      "Music or video apps running in the background may stutter if your CPU is maxed out.",
      *regpair("mmcss", [
          ("HKLM", SYSPROF, "SystemResponsiveness", 0, DWORD),
          ("HKLM", SYSPROF, "NetworkThrottlingIndex", 0xFFFFFFFF, DWORD),
          ("HKLM", SYSPROF + r"\Tasks\Games", "GPU Priority", 8, DWORD),
          ("HKLM", SYSPROF + r"\Tasks\Games", "Priority", 6, DWORD),
          ("HKLM", SYSPROF + r"\Tasks\Games", "Scheduling Category", "High", SZ),
          ("HKLM", SYSPROF + r"\Tasks\Games", "SFIO Priority", "High", SZ)]),
      done="Game scheduling priority raised.", undone="Scheduling settings restored."),
    T("throttle", PERF, "Turn off power throttling", "medium",
      "Turns off Windows Power Throttling, which slows background apps down to save energy.",
      "Higher power use and heat. On a laptop your battery life will drop.",
      *regpair("throttle", [("HKLM", r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling", "PowerThrottlingOff", 1, DWORD)]),
      done="Power throttling is off.", undone="Power throttling restored."),
    T("hags", PERF, "Hardware-accelerated GPU scheduling", "medium",
      "Turns on HAGS so your graphics card manages its own memory queue instead of Windows doing it.",
      "Only works on newer GPUs and drivers (ignored otherwise). A few games or older drivers can stutter or crash "
      "with it on. If that happens press Undo.",
      *regpair("hags", [("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 2, DWORD)]),
      reboot=True, done="GPU scheduling turned on. Restart your PC to apply.", undone="GPU scheduling restored. Restart your PC to apply."),
    T("timer", PERF, "High-resolution timer", "medium",
      "Lets every program use Windows' high-resolution timer (about 0.5 ms), which can make frame pacing and input "
      "feel more consistent.",
      "Slightly higher idle power use. The effect varies a lot between PCs and games.",
      *regpair("timer", [("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\kernel", "GlobalTimerResolutionRequests", 1, DWORD)]),
      reboot=True, done="Timer resolution requests enabled. Restart your PC to apply.", undone="Timer setting restored. Restart your PC to apply."),
    T("fse", PERF, "Turn off fullscreen optimizations (all games)", "medium",
      "Sets the GameConfigStore fullscreen behaviour values so Windows stops applying fullscreen optimizations to "
      "every game.",
      "Some newer games run better with them on. If one gets worse, press Undo.",
      *regpair("fse", [
          ("HKCU", r"System\GameConfigStore", "GameDVR_FSEBehaviorMode", 2, DWORD),
          ("HKCU", r"System\GameConfigStore", "GameDVR_HonorUserFSEBehaviorMode", 1, DWORD),
          ("HKCU", r"System\GameConfigStore", "GameDVR_FSEBehavior", 2, DWORD),
          ("HKCU", r"System\GameConfigStore", "GameDVR_DXGIHonorFSEWindowsCompatible", 1, DWORD)]),
      done="Fullscreen optimizations are off for all games.", undone="Fullscreen settings restored."),
    T("memcomp", PERF, "Turn off memory compression", "medium",
      "Stops Windows compressing idle data in RAM (runs Disable-MMAgent -MemoryCompression).",
      "Uses more real RAM. Fine on 16 GB or more, but on 8 GB or less it can cause slowdowns.",
      t_memcomp_apply, t_memcomp_undo, reboot=True, done="Memory compression is off. Restart your PC to apply.",
      undone="Memory compression restored. Restart your PC to apply."),
    T("usb", PERF, "Stop USB power saving", "low",
      "Turns off USB selective suspend so Windows never powers down your mouse, keyboard or headset to save energy.",
      "Slightly more power use. It can fix devices that lag when they wake up.",
      lambda: pc_apply("usb", [(SUB_USB, USBSUSPEND, 0)]), lambda: pc_undo("usb"),
      done="USB selective suspend is off.", undone="USB power saving restored."),

    T("nagle", NET, "Lower network latency (turn off Nagle)", "medium",
      "Sets TcpAckFrequency and TCPNoDelay to 1 on every network adapter so small game packets are sent straight "
      "away instead of being bundled.",
      "Can reduce ping spikes in some online games but may slightly lower speed for big downloads. Effects are small.",
      lambda: reg_apply("nagle", nagle_entries()), lambda: reg_undo("nagle"),
      reboot=True, done="Nagle's algorithm is off. Restart your PC to apply.", undone="Network settings restored. Restart your PC to apply."),
    T("dns", NET, "Fast DNS (Cloudflare)", "low",
      "Sets your active network adapters to Cloudflare DNS (1.1.1.1 and 1.0.0.1) and flushes the DNS cache.",
      "A network that needs its own DNS (work, school, some VPNs) may stop loading some sites. Undo restores your original DNS.",
      t_dns_apply, t_dns_undo, done="Cloudflare DNS is set.", undone="Your original DNS settings are restored."),
    T("deliveryopt", NET, "Stop sharing updates with other PCs", "low",
      "Sets Delivery Optimization to HTTP only, so Windows downloads updates from Microsoft and never uploads "
      "them to other PCs over your internet.",
      "None for most people. Updates still download normally.",
      *regpair("deliveryopt", [("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization", "DODownloadMode", 0, DWORD)]),
      done="Update sharing is off.", undone="Update sharing restored."),

    T("sysmain", SVC, "Turn off SysMain (Superfetch)", "medium",
      "Disables the SysMain service, which pre-loads apps you use often into memory.",
      "Apps can launch slower on hard drives. On an SSD you usually won't notice.",
      lambda: svc_disable("sysmain", ["SysMain"]), lambda: svc_restore("sysmain"),
      done="SysMain is off.", undone="SysMain restored."),
    T("wsearch", SVC, "Turn off Windows Search indexing", "medium",
      "Disables the Windows Search service so Windows stops indexing your files in the background.",
      "Searching in Start and File Explorer becomes much slower because nothing is indexed.",
      lambda: svc_disable("wsearch", ["WSearch"]), lambda: svc_restore("wsearch"),
      done="Windows Search indexing is off.", undone="Windows Search restored."),
    T("telemetry", SVC, "Reduce telemetry", "low",
      "Sets the telemetry policy to minimum, disables the DiagTrack and dmwappushservice services and turns off "
      "the Compatibility Appraiser and CEIP scheduled tasks.",
      "Windows Home may ignore the policy part. Feedback Hub and some diagnostic features stop working.",
      t_tel_apply, t_tel_undo, done="Telemetry reduced.", undone="Telemetry settings restored."),
    T("xbox", SVC, "Turn off Xbox services", "high",
      "Disables the four Xbox background services (XblAuthManager, XblGameSave, XboxGipSvc, XboxNetApiSvc).",
      "The Xbox app, Game Pass on PC, Xbox sign-in and some Microsoft Store games stop working until you press "
      "Undo. Games like Fortnite, Valorant and Minecraft Java are normally not affected.",
      lambda: svc_disable("xbox", ["XblAuthManager", "XblGameSave", "XboxGipSvc", "XboxNetApiSvc"]),
      lambda: svc_restore("xbox"), done="Xbox services are off.", undone="Xbox services restored."),
    T("edge", SVC, "Stop Edge running in the background", "low",
      "Sets the Edge policies StartupBoostEnabled and BackgroundModeEnabled to 0 so Edge doesn't start early or "
      "stay running after you close it.",
      "Edge may show 'managed by your organization' and opens a little slower the first time.",
      *regpair("edge", [
          ("HKLM", r"SOFTWARE\Policies\Microsoft\Edge", "StartupBoostEnabled", 0, DWORD),
          ("HKLM", r"SOFTWARE\Policies\Microsoft\Edge", "BackgroundModeEnabled", 0, DWORD)]),
      done="Edge background running is off.", undone="Edge settings restored."),
    T("wer", SVC, "Turn off Windows Error Reporting", "low",
      "Stops Windows collecting and sending crash reports.",
      "Crash information that Microsoft or a support person might ask for is no longer saved.",
      *regpair("wer", [("HKLM", r"SOFTWARE\Microsoft\Windows\Windows Error Reporting", "Disabled", 1, DWORD)]),
      done="Error reporting is off.", undone="Error reporting restored."),

    T("compclean", CLEAN, "Deep clean the Windows component store", "medium",
      "Runs DISM /StartComponentCleanup to remove old, superseded Windows update files (WinSxS). Can free several GB.",
      "Takes a few minutes and can't be undone: the oldest installed updates can no longer be uninstalled. "
      "Keep your PC plugged in.",
      t_compclean),
    T("shader", CLEAN, "Clear GPU shader caches", "low",
      "Deletes the NVIDIA, AMD and DirectX shader caches (D3DSCache, DXCache, GLCache).",
      "Games rebuild them the first time you launch them, so expect a little stutter the first time you play each game.",
      t_shader),
]
TWEAKS_BY_ID = {t["id"]: t for t in PREMIUM_TWEAKS}
CAT_INFO = {
    PERF: "Squeeze more out of your CPU, GPU and memory. Some of these trade power use for responsiveness.",
    NET: "Cut latency and stop Windows using your connection in the background.",
    SVC: "Switch off background services and data collection you don't need.",
    CLEAN: "Free up disk space. These deletions can't be undone.",
}


# ---------- animation helpers ----------
def fade_window(win, a0, a1, ms, done=None):
    steps = max(1, int(ms / 16))

    def step(i):
        try:
            if not win.winfo_exists():
                return
            win.attributes("-alpha", max(0.0, min(1.0, a0 + (a1 - a0) * (i / steps))))
        except tk.TclError:
            return
        if i < steps:
            win.after(16, lambda: step(i + 1))
        elif done:
            done()

    step(0)


def pulse(widget, prop, c1, c2, period=1.6):
    t0 = time.perf_counter()

    def tick():
        try:
            if not widget.winfo_exists():
                return
            k = (math.sin((time.perf_counter() - t0) * 2 * math.pi / period) + 1) / 2
            widget.config(**{prop: lerp(c1, c2, k)})
            widget.after(50, tick)
        except tk.TclError:
            pass

    tick()


def make_button(parent, text, cmd, color=RED, hover=RED_HOVER, size=10, padx=16, pady=6):
    b = tk.Button(parent, text=text, command=cmd, bg=color, fg="white", activebackground=hover,
                  activeforeground="white", relief="flat", font=(FONT, size, "bold"), padx=padx, pady=pady,
                  cursor="hand2", bd=0)
    b.base, b.hover = color, hover
    b.bind("<Enter>", lambda e: b.config(bg=b.hover))
    b.bind("<Leave>", lambda e: b.config(bg=b.base))
    return b


class AccentBar(tk.Canvas):
    """A thin red light that travels along the top of the window."""
    SEG = 90

    def __init__(self, master, height=3):
        super().__init__(master, height=height, bg=BG, highlightthickness=0)
        self.bar_h = height
        self.rects = []
        self.t0 = time.perf_counter()
        self.bind("<Configure>", self.layout)
        self.tick()

    def layout(self, e):
        self.delete("all")
        self.rects = []
        sw = e.width / self.SEG
        for i in range(self.SEG):
            self.rects.append(self.create_rectangle(i * sw, 0, (i + 1) * sw + 1, self.bar_h, fill=DARKRED, outline=""))

    def tick(self):
        try:
            if not self.winfo_exists():
                return
            t = time.perf_counter() - self.t0
            n = len(self.rects)
            for i, r in enumerate(self.rects):
                p = (i / n - t * 0.30) % 1.0
                self.itemconfig(r, fill=lerp(DARKRED, RED_HOVER, max(0.0, 1 - p * 2.6)))
            self.after(40, self.tick)
        except tk.TclError:
            pass


# ---------- boot splash ----------
class Splash(tk.Toplevel):
    W, H, DURATION = 760, 420, 4.0
    STATUS = [(0.0, "Starting engine..."), (0.2, "Reading system information..."), (0.45, "Loading premium tweaks..."),
              (0.7, "Preparing license module..."), (0.92, "Ready.")]

    def __init__(self, master, on_done):
        super().__init__(master)
        self.on_done = on_done
        self.overrideredirect(True)
        W, H = self.W, self.H
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{W}x{H}+{(sw - W) // 2}+{(sh - H) // 2}")
        self.configure(bg=BG)
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.c = tk.Canvas(self, width=W, height=H, bg=BG, highlightthickness=0)
        self.c.pack()
        self.grid_items = []
        for x in range(0, W, 40):
            self.grid_items.append(self.c.create_line(x, 0, x, H, fill=BG))
        for y in range(0, H, 40):
            self.grid_items.append(self.c.create_line(0, y, W, y, fill=BG))
        # scan line + trail
        self.scan = [self.c.create_line(0, 0, W, 0, fill=BG, width=2) for _ in range(5)]
        # letters
        word = "KYVØ"
        f = tkfont.Font(family=FONT, size=64, weight="bold")
        gap = 12
        widths = [f.measure(ch) for ch in word]
        total = sum(widths) + gap * (len(word) - 1)
        x = (W - total) / 2
        self.ly = 165
        self.letters = []
        for ch, wd in zip(word, widths):
            item = self.c.create_text(x, self.ly, text=ch, anchor="w", fill=BG, font=(FONT, 64, "bold"))
            self.letters.append((item, x))
            x += wd + gap
        self.total = total
        self.underline = self.c.create_line(W / 2, self.ly + 55, W / 2, self.ly + 55, fill=RED, width=3)
        self.sub = self.c.create_text(W / 2, 262, text="PREMIUM", fill=BG, font=(FONT, 16, "bold"))
        # progress
        self.bar_bg = self.c.create_rectangle(60, H - 64, W - 60, H - 60, fill=GREY, outline="")
        self.bar = self.c.create_rectangle(60, H - 64, 60, H - 60, fill=RED, outline="")
        self.status = self.c.create_text(60, H - 84, text="", anchor="w", fill=MUTED, font=("Consolas", 10))
        self.pct = self.c.create_text(W - 60, H - 84, text="0%", anchor="e", fill=MUTED, font=("Consolas", 10))
        self.c.create_text(W / 2, H - 28, text=f"v{VERSION}", fill=MUTED, font=(FONT, 8))
        self.border = self.c.create_rectangle(1, 1, W - 1, H - 1, outline=DARKRED, width=2)
        self.t0 = None

    def start(self):
        self.t0 = time.perf_counter()
        self.tick()

    def tick(self):
        try:
            if not self.winfo_exists():
                return
            t = time.perf_counter() - self.t0
            self.draw(t)
            if t >= self.DURATION:
                fade_window(self, 1.0, 0.0, 240, self.finish)
                return
            self.after(16, self.tick)
        except tk.TclError:
            self.finish()

    def finish(self):
        try:
            self.destroy()
        except tk.TclError:
            pass
        self.on_done()

    def draw(self, t):
        c, W, H = self.c, self.W, self.H
        # border and grid fade in
        c.itemconfig(self.border, outline=lerp(DARKRED, RED, ease(t / 1.2)))
        if t < 1.3:
            col = lerp(BG, GRID, ease(t / 1.0))
            for g in self.grid_items:
                c.itemconfig(g, fill=col)
        # scan line sweeping down repeatedly
        y = ((t * 0.85) % 1.0) * H
        for i, item in enumerate(self.scan):
            c.coords(item, 0, y - i * 5, W, y - i * 5)
            c.itemconfig(item, fill=lerp(BG, RED, max(0.0, 0.55 - i * 0.12)))
        # letters appear one after another with a glitch
        for i, (item, bx) in enumerate(self.letters):
            p = (t - (0.45 + i * 0.28)) / 0.28
            if p <= 0:
                continue
            if p < 1.5:
                dx = random.randint(-8, 8)
                col = RED_HOVER if random.random() < 0.45 else lerp(BG, FG, ease(p))
            else:
                dx, col = 0, FG
            c.coords(item, bx + dx, self.ly + (random.randint(-2, 2) if p < 1.5 else 0))
            c.itemconfig(item, fill=col)
        # underline grows
        half = ease((t - 1.7) / 0.7) * (self.total / 2 + 20)
        c.coords(self.underline, W / 2 - half, self.ly + 55, W / 2 + half, self.ly + 55)
        # PREMIUM fades in with letter-spacing settling
        p = (t - 1.9) / 0.9
        n = max(1, 5 - int(ease(p) * 4.2))
        c.itemconfig(self.sub, text=(" " * n).join("PREMIUM"), fill=lerp(BG, RED_HOVER, ease(p)))
        # progress
        prog = ease((t - 0.3) / (self.DURATION - 0.8))
        c.coords(self.bar, 60, H - 64, 60 + (W - 120) * prog, H - 60)
        c.itemconfig(self.pct, text=f"{int(prog * 100)}%")
        msg = self.STATUS[0][1]
        for thr, text in self.STATUS:
            if prog >= thr:
                msg = text
        c.itemconfig(self.status, text=msg)


# ---------- licence key screen ----------
class LoginView(tk.Frame):
    def __init__(self, master, app, message=""):
        super().__init__(master, bg=BG)
        self.app = app
        self.busy = False
        AccentBar(self).pack(fill="x")
        self.card = tk.Frame(self, bg=CARD, highlightbackground=DARKRED, highlightthickness=1)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        inner = tk.Frame(self.card, bg=CARD)
        inner.pack(padx=56, pady=40)
        tk.Label(inner, text="KYVØ", bg=CARD, fg=FG, font=(FONT, 44, "bold")).pack()
        self.sub = tk.Label(inner, text="P R E M I U M", bg=CARD, fg=RED, font=(FONT, 13, "bold"))
        self.sub.pack()
        pulse(self.sub, "fg", RED, RED_HOVER, 1.8)
        tk.Label(inner, text="Enter your license key to unlock premium tweaks.", bg=CARD, fg=MUTED,
                 font=(FONT, 10)).pack(pady=(18, 12))
        self.var = tk.StringVar()
        self.entry = tk.Entry(inner, textvariable=self.var, width=26, justify="center", bg=BG, fg=FG,
                              insertbackground=RED, relief="flat", font=("Consolas", 15), highlightthickness=1,
                              highlightbackground=GREY, highlightcolor=RED)
        self.entry.pack(pady=4, ipady=9)
        self.entry.bind("<Return>", lambda e: self.submit())
        self.var.trace_add("write", self.autoformat)
        self.msg = tk.Label(inner, text=message, bg=CARD, fg=RED_HOVER if message else MUTED, font=(FONT, 9),
                            wraplength=360, justify="center")
        self.msg.pack(pady=(8, 8))
        self.btn = make_button(inner, "Activate", self.submit, size=11, pady=9)
        self.btn.pack(fill="x")
        buy = tk.Label(inner, text="Don't have a key?  Buy Premium for £15", bg=CARD, fg=SOFT,
                       font=(FONT, 9, "underline"), cursor="hand2")
        buy.pack(pady=(16, 0))
        buy.bind("<Button-1>", lambda e: webbrowser.open(PAYPAL_URL))
        buy.bind("<Enter>", lambda e: buy.config(fg=RED_HOVER))
        buy.bind("<Leave>", lambda e: buy.config(fg=SOFT))
        self.after(200, self.entry.focus_set)

    def autoformat(self, *_):
        n = norm_key(self.var.get())[:20]
        pretty = "-".join([n[:4]] + [n[i:i + 4] for i in range(4, len(n), 4)]) if n else ""
        if pretty != self.var.get():
            self.var.set(pretty)
            self.entry.icursor("end")

    def submit(self):
        if self.busy:
            return
        key = self.var.get()
        self.busy = True
        self.btn.config(text="Checking...", state="disabled")
        self.msg.config(text="", fg=MUTED)

        def worker():
            ok, text = check_key(key)
            self.app.ui_call(lambda: self.result(ok, text, key))

        threading.Thread(target=worker, daemon=True).start()

    def result(self, ok, text, key):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        if ok:
            save_key(key)
            self.msg.config(text="ACCESS GRANTED", fg=RED_HOVER, font=(FONT, 12, "bold"))
            self.btn.config(text="Unlocked")
            self.flash(0)
            self.after(1000, self.app.show_dashboard)
        else:
            self.busy = False
            self.btn.config(text="Activate", state="normal")
            self.msg.config(text=text, fg=RED_HOVER)
            self.shake([-14, 14, -10, 10, -6, 6, -3, 3, 0])

    def flash(self, i):
        try:
            if not self.winfo_exists() or i > 14:
                return
            self.card.config(highlightbackground=lerp(DARKRED, RED_HOVER, 1 - abs(i - 7) / 7))
            self.after(35, lambda: self.flash(i + 1))
        except tk.TclError:
            pass

    def shake(self, offsets):
        try:
            if not self.winfo_exists() or not offsets:
                return
            self.card.place_configure(x=offsets[0])
            self.after(32, lambda: self.shake(offsets[1:]))
        except tk.TclError:
            pass


# ---------- main dashboard ----------
class Dashboard(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.busy = False
        self.gen = 0
        self.refs = {}
        self.cat = PERF
        AccentBar(self).pack(side="top", fill="x")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        self.build_sidebar(body)
        self.build_main(body)
        self.write("Welcome to KYVØ PREMIUM. Every tweak says what it does and what could go wrong.")
        if not is_admin():
            self.write("Warning: not running as administrator. Most tweaks will fail. Restart the app as administrator.")
        self.show_cat(PERF)

    # -- helpers
    def wrapped(self, parent, text, **kw):
        lbl = tk.Label(parent, text=text, justify="left", wraplength=440, **kw)
        parent.bind("<Configure>", lambda e, l=lbl: l.config(wraplength=max(200, e.width - 10)), add="+")
        return lbl

    def bar(self, parent, frac):
        c = tk.Canvas(parent, height=5, bg=GREY, highlightthickness=0)
        c.pack(fill="x", pady=(3, 12))
        st = {"w": 0, "p": 0.0}

        def redraw():
            c.delete("all")
            c.create_rectangle(0, 0, st["w"] * min(frac, 1) * st["p"], 5, fill=RED, outline="")

        def on_conf(e):
            st["w"] = e.width
            redraw()

        def anim(i=0):
            try:
                if not c.winfo_exists():
                    return
                st["p"] = ease(i / 28)
                redraw()
                if i < 28:
                    c.after(24, lambda: anim(i + 1))
            except tk.TclError:
                pass

        c.bind("<Configure>", on_conf)
        c.after(500, anim)

    def build_sidebar(self, body):
        side = tk.Frame(body, bg=BG, width=290)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        pad = tk.Frame(side, bg=BG)
        pad.pack(fill="both", expand=True, padx=26, pady=22)
        tk.Label(pad, text="KYVØ", bg=BG, fg=FG, font=(FONT, 34, "bold")).pack(anchor="w")
        sub = tk.Label(pad, text="P R E M I U M", bg=BG, fg=RED, font=(FONT, 12, "bold"))
        sub.pack(anchor="w")
        pulse(sub, "fg", RED, RED_HOVER, 1.8)
        tk.Frame(pad, bg=RED, height=3, width=90).pack(anchor="w", pady=(8, 18))

        tk.Label(pad, text="YOUR PC", bg=BG, fg=FG, font=(FONT, 9, "bold")).pack(anchor="w", pady=(0, 6))
        for k, v in (("System", windows_name()), ("CPU", cpu_name()), ("Threads", str(os.cpu_count()))):
            row = tk.Frame(pad, bg=BG)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=k, bg=BG, fg=MUTED, font=(FONT, 9), width=7, anchor="w").pack(side="left", anchor="n")
            tk.Label(row, text=v, bg=BG, fg=FG, font=(FONT, 9), anchor="w", justify="left",
                     wraplength=160).pack(side="left", anchor="n")
        mem_text, mem_frac = memory_info()
        drv_text, drv_frac = drive_info()
        tk.Frame(pad, bg=BG, height=8).pack()
        for label, text, frac in (("Memory", mem_text, mem_frac), ("System drive", drv_text, drv_frac)):
            row = tk.Frame(pad, bg=BG)
            row.pack(fill="x")
            tk.Label(row, text=label, bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="left")
            tk.Label(row, text=text, bg=BG, fg=FG, font=(FONT, 9)).pack(side="right")
            self.bar(pad, frac)

        bottom = tk.Frame(pad, bg=BG)
        bottom.pack(side="bottom", fill="x")
        n = norm_key(saved_key() or "")
        masked = f"KYVO-****-****-****-{n[-4:]}" if len(n) >= 4 else "Licensed"
        lic = tk.Frame(bottom, bg=BG)
        lic.pack(fill="x", pady=(0, 8))
        tk.Label(lic, text="● LICENSED", bg=BG, fg=RED_HOVER, font=(FONT, 8, "bold")).pack(side="left")
        out = tk.Label(lic, text="Sign out", bg=BG, fg=MUTED, font=(FONT, 8, "underline"), cursor="hand2")
        out.pack(side="right")
        out.bind("<Button-1>", lambda e: self.sign_out())
        tk.Label(bottom, text=masked, bg=BG, fg=MUTED, font=("Consolas", 8)).pack(anchor="w", pady=(0, 10))
        make_button(bottom, "Create restore point", self.restore_point, color=GREY, hover=GREY_HOVER).pack(fill="x", pady=(0, 6))
        make_button(bottom, "Apply all LOW-risk tweaks", self.apply_all_low).pack(fill="x", pady=(0, 6))
        make_button(bottom, "♪  Follow on TikTok", lambda: webbrowser.open(TIKTOK_URL), color=GREY, hover=GREY_HOVER).pack(fill="x")
        tk.Label(bottom, text=TIKTOK_HANDLE, bg=BG, fg=MUTED, font=(FONT, 9)).pack(pady=(6, 6))
        tk.Label(bottom, text=f"KYVØ PREMIUM v{VERSION}", bg=BG, fg=MUTED, font=(FONT, 8)).pack()

    def build_main(self, body):
        main = tk.Frame(body, bg=BG)
        main.pack(side="right", fill="both", expand=True, padx=(0, 24), pady=22)
        head = tk.Frame(main, bg=BG)
        head.pack(fill="x")
        titles = tk.Frame(head, bg=BG)
        titles.pack(side="left")
        tk.Label(titles, text="Premium Tweaks", bg=BG, fg=FG, font=(FONT, 24, "bold")).pack(anchor="w")
        tk.Label(titles, text="Powerful and sometimes risky. Read the risk line before you press Apply.",
                 bg=BG, fg=MUTED, font=(FONT, 10)).pack(anchor="w")
        status = tk.Frame(head, bg=BG)
        status.pack(side="right", anchor="n")
        self.dot = tk.Label(status, text="●", bg=BG, fg=RED, font=(FONT, 10))
        self.dot.pack(side="left")
        pulse(self.dot, "fg", DARKRED, RED_HOVER, 2.2)
        self.status = tk.Label(status, text="Ready", bg=BG, fg=FG, font=(FONT, 10))
        self.status.pack(side="left", padx=(4, 0))

        tabs = tk.Frame(main, bg=BG)
        tabs.pack(fill="x", pady=(14, 0))
        self.tabs = {}
        for cat in (PERF, NET, SVC, CLEAN):
            t = tk.Frame(tabs, bg=BG, cursor="hand2")
            t.pack(side="left", padx=(0, 22))
            lab = tk.Label(t, text=cat, bg=BG, fg=MUTED, font=(FONT, 11, "bold"), cursor="hand2")
            lab.pack()
            line = tk.Frame(t, bg=BG, height=2)
            line.pack(fill="x", pady=(3, 0))
            for w in (t, lab):
                w.bind("<Button-1>", lambda e, c=cat: self.show_cat(c))
            self.tabs[cat] = (lab, line)

        self.log = tk.Text(main, height=5, bg=CARD, fg=FG, relief="flat", font=("Consolas", 9),
                           state="disabled", padx=10, pady=8)
        self.log.pack(side="bottom", fill="x")
        tk.Label(main, text="ACTIVITY", bg=BG, fg=FG, font=(FONT, 9, "bold")).pack(side="bottom", anchor="w", pady=(0, 2))

        wrap = tk.Frame(main, bg=BG)
        wrap.pack(fill="both", expand=True, pady=(10, 8))
        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview, style="Kyvo.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BG)
        win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(win, width=e.width))
        self.app.scroll_canvas = self.canvas

    # -- pages and cards
    def show_cat(self, cat):
        self.cat = cat
        self.gen += 1
        gen = self.gen
        for w in self.inner.winfo_children():
            w.destroy()
        self.refs = {}
        for key, (lab, line) in self.tabs.items():
            lab.config(fg=FG if key == cat else MUTED)
            line.config(bg=RED if key == cat else BG)
        self.canvas.yview_moveto(0)
        tk.Label(self.inner, text=CAT_INFO[cat], bg=BG, fg=MUTED, font=(FONT, 9), anchor="w", justify="left",
                 wraplength=620).pack(anchor="w", pady=(6, 4))
        items = [t for t in PREMIUM_TWEAKS if t["cat"] == cat]

        def reveal(i=0):
            try:
                if gen != self.gen or not self.winfo_exists() or i >= len(items):
                    return
                self.add_card(items[i])
                self.refresh_badges()
                self.after(70, lambda: reveal(i + 1))
            except tk.TclError:
                pass

        reveal()

    def add_card(self, t):
        col = RISK_COL[t["risk"]]
        card = tk.Frame(self.inner, bg=CARD, highlightthickness=1, highlightbackground=CARD)
        card.pack(fill="x", pady=5, padx=(0, 8))
        tk.Frame(card, bg=col, width=4).pack(side="left", fill="y")
        right = tk.Frame(card, bg=CARD)
        right.pack(side="right", padx=16)
        left = tk.Frame(card, bg=CARD)
        left.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        top = tk.Frame(left, bg=CARD)
        top.pack(anchor="w")
        tk.Label(top, text=t["name"], bg=CARD, fg=FG, font=(FONT, 11, "bold")).pack(side="left")
        tk.Label(top, text=f"{t['risk'].upper()} RISK", bg=CARD, fg=col, font=(FONT, 8, "bold")).pack(side="left", padx=(10, 0))
        if t["reboot"]:
            tk.Label(top, text="RESTART NEEDED", bg=CARD, fg=MUTED, font=(FONT, 8, "bold")).pack(side="left", padx=(10, 0))
        active = tk.Label(top, text="", bg=CARD, fg=RED_HOVER, font=(FONT, 8, "bold"))
        active.pack(side="left", padx=(10, 0))
        self.wrapped(left, "What it does:  " + t["does"], bg=CARD, fg=SOFT, font=(FONT, 9)).pack(anchor="w", pady=(4, 0))
        self.wrapped(left, "Risk:  " + t["risk_note"], bg=CARD, fg=col, font=(FONT, 9)).pack(anchor="w", pady=(3, 0))
        apply_btn = make_button(right, "Apply" if t["undo"] else "Run", lambda: self.run_tweak(t))
        apply_btn.pack(pady=2, fill="x")
        if t["undo"]:
            make_button(right, "Undo", lambda: self.run_tweak(t, undo=True), color=GREY, hover=GREY_HOVER).pack(pady=2, fill="x")
        self.refs[t["id"]] = {"active": active, "apply": apply_btn}
        self.bind_hover(card)

    def bind_hover(self, card):
        def inside():
            try:
                x, y = card.winfo_pointerxy()
                w = card.winfo_containing(x, y)
            except Exception:
                return False
            while w is not None:
                if w == card:
                    return True
                w = w.master
            return False

        def enter(e):
            card.config(highlightbackground=RED)

        def leave(e):
            if not inside():
                card.config(highlightbackground=CARD)

        def walk(w):
            w.bind("<Enter>", enter, add="+")
            w.bind("<Leave>", leave, add="+")
            for ch in w.winfo_children():
                walk(ch)

        walk(card)

    def refresh_badges(self):
        applied = set(load_state().get("p_applied", []))
        for tid, r in self.refs.items():
            try:
                r["active"].config(text="● ACTIVE" if tid in applied else "")
            except tk.TclError:
                pass

    # -- log / status
    def write(self, msg):
        try:
            self.log.config(state="normal")
            self.log.insert("end", f"[{time.strftime('%H:%M')}]  {msg}\n")
            self.log.see("end")
            self.log.config(state="disabled")
        except tk.TclError:
            pass

    def set_busy(self, on):
        self.busy = on
        try:
            self.status.config(text="Working..." if on else "Ready")
        except tk.TclError:
            pass

    # -- actions
    def run_tweak(self, t, undo=False):
        if self.busy:
            self.write("Please wait for the current tweak to finish.")
            return
        if not is_admin():
            self.write(NEED_ADMIN)
            return
        func = t["undo"] if undo else t["apply"]
        if not undo and (t["risk"] != "low" or t["undo"] is None):
            text = (f"{t['name']}\n\nWhat it does: {t['does']}\n\nRisk ({t['risk'].upper()}): {t['risk_note']}\n\n"
                    "Tip: create a restore point first (button in the sidebar).\n\nApply it?")
            if not messagebox.askokcancel("KYVØ PREMIUM", text, icon="warning" if t["risk"] == "high" else "question"):
                return
        self.set_busy(True)

        def worker():
            ok = True
            try:
                res = func()
                message = res if isinstance(res, str) else (t["undone"] if undo else t["done"])
            except TweakError as e:
                ok, message = False, str(e)
            except subprocess.TimeoutExpired:
                ok, message = False, "That took too long and was stopped. Nothing else was changed."
            except Exception as e:
                ok, message = False, f"Failed: {e}"
            if ok and t["undo"] is not None:
                st = load_state()
                applied = set(st.get("p_applied", []))
                (applied.discard if undo else applied.add)(t["id"])
                st["p_applied"] = sorted(applied)
                save_state(st)
            self.app.ui_call(lambda: self.after_tweak(message))

        threading.Thread(target=worker, daemon=True).start()

    def after_tweak(self, message):
        self.set_busy(False)
        self.write(message)
        self.refresh_badges()

    def apply_all_low(self):
        if self.busy:
            self.write("Please wait for the current tweak to finish.")
            return
        if not is_admin():
            self.write(NEED_ADMIN)
            return
        applied = set(load_state().get("p_applied", []))
        todo = [t for t in PREMIUM_TWEAKS if t["risk"] == "low" and t["undo"] and t["id"] not in applied]
        if not todo:
            self.write("All LOW-risk tweaks are already on.")
            return
        names = "\n".join("  - " + t["name"] for t in todo)
        if not messagebox.askokcancel("KYVØ PREMIUM", f"Apply these LOW-risk tweaks?\n\n{names}\n\nEach one can be undone."):
            return
        self.set_busy(True)

        def worker():
            for t in todo:
                try:
                    t["apply"]()
                    st = load_state()
                    ap = set(st.get("p_applied", []))
                    ap.add(t["id"])
                    st["p_applied"] = sorted(ap)
                    save_state(st)
                    msg = f"{t['name']}: done."
                except TweakError as e:
                    msg = f"{t['name']}: {e}"
                except Exception as e:
                    msg = f"{t['name']}: failed ({e})"
                self.app.ui_call(lambda m=msg: self.write(m))
            self.app.ui_call(lambda: self.after_tweak("Finished applying LOW-risk tweaks."))

        threading.Thread(target=worker, daemon=True).start()

    def restore_point(self):
        if self.busy:
            self.write("Please wait for the current tweak to finish.")
            return
        self.set_busy(True)
        self.write("Creating a restore point, this can take a minute...")

        def worker():
            try:
                message = create_restore_point()
            except TweakError as e:
                message = str(e)
            except Exception as e:
                message = f"Failed: {e}"
            self.app.ui_call(lambda: self.after_tweak(message))

        threading.Thread(target=worker, daemon=True).start()

    def sign_out(self):
        if messagebox.askokcancel("KYVØ PREMIUM", "Sign out? You'll need to enter your key again."):
            forget_key()
            self.app.show_login()


# ---------- application window ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("KYVØ PREMIUM")
        self.configure(bg=BG)
        w, h = 1140, 820
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(w, sw - 80), min(h, sh - 120)
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 20)}")
        self.minsize(960, 640)
        self.scroll_canvas = None
        self.q = queue.Queue()
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("Kyvo.Vertical.TScrollbar", background=GREY, troughcolor=BG, bordercolor=BG,
                     arrowcolor=FG, lightcolor=GREY, darkcolor=GREY)
        st.map("Kyvo.Vertical.TScrollbar", background=[("active", RED)])
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.bind_all("<MouseWheel>", self.on_wheel)
        self.withdraw()
        self.poll()
        try:
            Splash(self, self.after_splash).start()
        except Exception:
            self.after_splash()

    # thread-safe way for worker threads to touch the UI
    def ui_call(self, fn):
        self.q.put(fn)

    def poll(self):
        try:
            while True:
                self.q.get_nowait()()
        except queue.Empty:
            pass
        except Exception:
            pass
        self.after(40, self.poll)

    def on_wheel(self, e):
        try:
            if self.scroll_canvas is not None and e.widget.winfo_toplevel() is self:
                self.scroll_canvas.yview_scroll(int(-e.delta / 120), "units")
        except Exception:
            pass

    def clear(self):
        self.scroll_canvas = None
        for w in self.container.winfo_children():
            w.destroy()

    def build_login(self, message=""):
        self.clear()
        LoginView(self.container, self, message).pack(fill="both", expand=True)

    def build_dashboard(self):
        self.clear()
        Dashboard(self.container, self).pack(fill="both", expand=True)

    def swap(self, build):
        def go():
            build()
            fade_window(self, 0.0, 1.0, 240)

        fade_window(self, 1.0, 0.0, 160, go)

    def show_login(self, message=""):
        self.swap(lambda: self.build_login(message))

    def show_dashboard(self):
        self.swap(self.build_dashboard)

    def after_splash(self):
        self.attributes("-alpha", 0.0)
        self.deiconify()
        self.lift()
        fade_window(self, 0.0, 1.0, 260)
        key = saved_key()
        if not key:
            self.build_login()
            return
        tk.Label(self.container, text="Checking your license...", bg=BG, fg=MUTED, font=(FONT, 11)).place(relx=0.5, rely=0.5, anchor="center")

        def worker():
            ok, text = check_key(key)
            if ok:
                self.ui_call(self.build_dashboard)
            else:
                forget_key()
                self.ui_call(lambda: self.build_login(text))

        threading.Thread(target=worker, daemon=True).start()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()


if __name__ == "__main__":
    main()
