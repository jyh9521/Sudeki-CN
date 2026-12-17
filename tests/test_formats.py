"""Format tests. Synthetic data only; the real-install round trip runs when
SUDEKI_GAME points at the GOG install.

    python -m unittest discover -s tests
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sudeki_loc import wrap  # noqa: E402
from sudeki_loc.baf import Baf, Entry, name_hash  # noqa: E402
from sudeki_loc.font import Glyph, Pdo, read_tga, write_tga  # noqa: E402
from sudeki_loc.texts import SpeechFile, StringBank, UiStrings, split_speech_block  # noqa: E402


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
        sp = (g / "sound/Speech/speech.1.sf").read_bytes()
        self.assertEqual(SpeechFile.parse(sp).build(), sp)


if __name__ == "__main__":
    unittest.main()
