"""Format tests. Synthetic data only; the real-install round trip runs when
SUDEKI_GAME points at the GOG install.

    python -m unittest discover -s tests
"""
import json
import os
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sudeki_loc import wrap  # noqa: E402
from sudeki_loc.baf import Baf, Entry, name_hash  # noqa: E402
from sudeki_loc.font import Glyph, Pdo, read_tga, write_tga  # noqa: E402
from sudeki_loc import game as G  # noqa: E402
from sudeki_loc.sqx import Sqx  # noqa: E402
from sudeki_loc.texts import Credits, LayoutFile, SpeechFile, StringBank, UiStrings, UiTable, split_speech_block  # noqa: E402


class BafTest(unittest.TestCase):
    def test_hash_known_names(self):
        self.assertEqual(name_hash("VERDANA_16.PDO"), 0x8C6966DC)
        self.assertEqual(name_hash("Strings.1.dat"), 0xFD092E42)
        self.assertEqual(name_hash("UIStringDataENG.mao"), 0x9FBD7DD2)

    def test_build_parse(self):
        a = Baf(4, [Entry(name_hash("A.TXT"), b"abc"), Entry(0x12345601, b"x" * 0x900)], 1, 0xDEADBEEF, 0x69)
        raw = a.build()
        self.assertEqual(len(raw) % 0x800, 0)
        self.assertEqual(raw[-1], 0x69)
        b = Baf.parse(raw)
        self.assertEqual(b.get("a.txt"), b"abc")
        self.assertEqual(b.get(0x12345601), b"x" * 0x900)
        self.assertEqual(b.build(), raw)
        b.put("NEW.BIN", b"new")
        self.assertEqual(Baf.parse(b.build()).get("NEW.BIN"), b"new")


class TextTest(unittest.TestCase):
    def test_string_bank(self):
        sb = StringBank(3, [(1, [(7, "Hello"), (3, "")]), (37, [(9, "World")])])
        raw = sb.build()
        sb2 = StringBank.parse(raw)
        self.assertEqual(list(sb2.items()), [(1, 7, "Hello"), (1, 3, ""), (37, 9, "World")])
        sb2.replace({(1, 7): "你好"})
        self.assertEqual(dict(((g, s), t) for g, s, t in StringBank.parse(sb2.build()).items())[(1, 7)], "你好")

    def test_ui(self):
        u = UiStrings(1, ["Save", "", "退出"])
        self.assertEqual(UiStrings.parse(u.build()).strings, ["Save", "", "退出"])

    def test_speech(self):
        tail = b"\x00\x00\x0c\x00\x00\x00binary"
        sf = SpeechFile(4, [(10, ["Hi there.", "Yes", "No"], tail), (11, [], b"\x00\x00")])
        sf2 = SpeechFile.parse(sf.build())
        self.assertEqual(sf2.blocks, sf.blocks)
        sf2.replace({(10, 0): "你好，朋友！"})
        bid, lines, t = SpeechFile.parse(sf2.build()).blocks[0]
        self.assertEqual(lines, ["你好，朋友！", "Yes", "No"])
        self.assertEqual(t, tail)
        self.assertEqual(split_speech_block(b"\x02\x00H\x00i\x00\x00\x00")[0], ["Hi"])


    def test_table(self):
        t = UiTable(1, 2, [(0, "NewGame", ["New Game", "Nouvelle partie"]), (1, "Empty", ["", ""])])
        self.assertEqual(UiTable.parse(t.build()), t)

    def test_layout(self):
        label = bytes(0x24) + "BACK".encode("utf-16le").ljust(1024, b"\0")
        line = struct.pack("<I", 3) + "Quit?".encode("utf-16le").ljust(1024, b"\0")
        recs = struct.pack("<8I", 7, 2, 0, len(label), 8, 3, len(label), len(line))
        raw = struct.pack("<3I", 12 + len(recs) + len(label) + len(line), 1, 2) + recs + label + line
        f = LayoutFile(raw)
        self.assertEqual(f.build(), raw)
        self.assertEqual(list(f.slots.values()), ["BACK", "Quit?"])
        f.put(min(f.slots), "返回")
        g = LayoutFile(f.build())
        self.assertEqual((len(g.build()), list(g.slots.values())), (len(raw), ["返回", "Quit?"]))
        with self.assertRaises(ValueError):
            f.put(min(f.slots), "长" * 512)

    def test_credits(self):
        raw = b"\xff\xfe" + "A\r\n\r\nB".encode("utf-16le")
        self.assertEqual(Credits(raw).build(), raw)


class TextureTest(unittest.TestCase):
    def test_mips(self):
        import numpy as np

        for fmt, bpp, pal in ((6, 4, b""), (0x0B, 1, bytes(c for i in range(256) for c in (i, i, i, 255)))):
            size = (8 * 8 + 4 * 4) * bpp
            word = 0x29 | fmt << 8 | 2 << 16 | 3 << 20 | 3 << 24
            raw = (bytes(size) + pal).ljust(0x7FC, b"\0") + struct.pack("<I", word)
            t = Sqx(raw)
            self.assertEqual((t.width, t.height, t.mips), (8, 8, 2))
            img = np.zeros((8, 8, 4), np.uint8)
            img[:, :, 3] = 255
            img[:, :4, :3] = 200
            t.replace(img)
            u = Sqx(t.build())
            self.assertEqual(len(u.build()), len(raw))
            self.assertTrue((u.pixels(0) == img).all())
            self.assertTrue((u.pixels(1) == img[::2, ::2]).all())


class WrapTest(unittest.TestCase):
    def test_round_trip(self):
        for t in ["你好，世界！", "按 <img filename='SUI_Button_Y' width='32' height='24'> 键", "HP：+500", "“好”……走吧。"]:
            self.assertEqual(wrap.decode(wrap.encode(t)), t)

    def test_rules(self):
        e = wrap.encode("你好，世界！")
        self.assertEqual(e, "你 好， 世 界！")
        self.assertNotIn(" ", wrap.encode("<colour='00ffff'>A</colour>").replace("<colour='00ffff'>", ""))


class FontTest(unittest.TestCase):
    def test_pdo(self):
        head = bytes(0x4C)
        p = Pdo(head, b"\x41\x00\x56\x00\xff\xff", [Glyph(0x41, 0, 0, 1, 2, 10, 28, 0, -2, 12, -1)], b"\x01\x00\x00\x00")
        self.assertEqual(Pdo.parse(p.build()).glyphs, p.glyphs)

    def test_tga(self):
        from PIL import Image

        im = Image.new("RGBA", (4, 2), (1, 2, 3, 4))
        im.putpixel((0, 0), (255, 0, 0, 255))
        for desc in (0x08, 0x28):
            back, d = read_tga(write_tga(im, desc))
            self.assertEqual(d, desc)
            self.assertEqual(back.getpixel((0, 0)), (255, 0, 0, 255))


class PunctuationTest(unittest.TestCase):
    def test_scene_texts_end_with_a_stop(self):
        """Subtitles and texts shown in scenes always end with punctuation."""
        sys.path.insert(0, str(ROOT / "tools"))
        from sudeki import CUTSCENE, SEEDS

        strings = json.loads((SEEDS / "strings.json").read_text(encoding="utf-8"))
        texts = {f"str:1:{i}": strings[f"str:1:{i}"] for i in CUTSCENE}
        texts.update(json.loads((SEEDS / "speech.json").read_text(encoding="utf-8")))
        # yes / no buttons and a signed letter
        for k in ("sp:2177:1", "sp:2177:2", "sp:4551:0"):
            del texts[k]
        bad = [k for k, t in texts.items() if not re.sub(r"<[^>]*>", "", t).rstrip().endswith(tuple("。！？…—”）"))]
        self.assertEqual(bad, [])


@unittest.skipUnless(os.environ.get("SUDEKI_GAME"), "set SUDEKI_GAME to the install to run")
class RealInstallTest(unittest.TestCase):
    def test_round_trips(self):
        g = Path(os.environ["SUDEKI_GAME"])
        raw = (g / "Fonts.baf").read_bytes()
        a = Baf.parse(raw)
        self.assertEqual(a.build(), raw)
        s = a.get("Strings.1.dat")
        self.assertEqual(StringBank.parse(s).build(), s)
        for n in ("VERDANA_16.PDO", "VERDANA_18.PDO"):
            self.assertEqual(Pdo.parse(a.get(n)).build(), a.get(n))
        self.assertEqual(UiTable.parse(a.get(G.UI_TABLE)).build(), a.get(G.UI_TABLE))
        self.assertEqual(Credits(a.get(G.CREDITS)).build(), a.get(G.CREDITS))
        self.assertEqual(G.read_exe_text(g, G.QUIT_PROMPT_RVA), "Are you sure you want to quit?")
        texts = 0
        for m in G.LAYOUTS:
            raw = G.read_soldata_entry(g, G.layout_name(m))
            f = LayoutFile(raw)
            for o, t in list(f.slots.items()):
                f.put(o, t)
                texts += 1
            self.assertEqual(f.build(), raw)
        self.assertEqual(texts, 141)
        sp = (g / "sound/Speech/speech.1.sf").read_bytes()
        self.assertEqual(SpeechFile.parse(sp).build(), sp)


if __name__ == "__main__":
    unittest.main()
