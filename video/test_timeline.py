"""Run with `python -m unittest test_timeline` in video/. No GPU or downloads required."""

import unittest

import film
import plan
from paths import ROOT, VIDEO, GERBERS


class FilmTest(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(film.N, 8266)
        self.assertEqual(plan.SEG[0][1], 0)
        for previous, following in zip(plan.SEG, plan.SEG[1:]):
            self.assertEqual(previous[2], following[1])
        self.assertEqual(plan.SEG[-1], ("J", plan.AT["J"], plan.TOTAL))
        self.assertLess(plan.AT["J"], plan.TITLE)
        self.assertLess(plan.TITLE, plan.TOTAL)
        self.assertEqual(film.need(film.N - 1), ["J/1041"])

    def test_pieces(self):
        frames = [i for c in range(film.NP) for i in film.piece_frames(c)]
        self.assertEqual(frames, list(range(film.N)))
        self.assertEqual(len(film.piece_frames(film.NP - 1)), 106)
        self.assertEqual(film.NEED[-1], {f"J/{i:04d}" for i in range(936, 1042)})
        with self.assertRaises(ValueError):
            film.piece_frames(film.NP)

    def test_source_frames(self):
        for frame in film.ALL:
            shot, index = frame.split("/")
            if shot in plan.RENDER:
                self.assertIn(int(index), range(2 * plan.RENDER[shot]), frame)
            else:
                self.assertIn(shot, film.MODEL)

    def test_inputs(self):
        assets = [
            ROOT / name
            for name in (
                "models/zhanyou-totem.blend",
                "models/zhanyou-totem-200mm.stl",
                "stands/minimal-stands.blend",
                "stickers/college-b5-print.pdf",
                "coin/design.py",
                "coin/front.svg",
                "coin/back.svg",
                "crystal/points.py",
            )
        ]
        assets.extend(
            GERBERS / f"{board}-gerber.zip"
            for board in (
                "zhanyou-totem",
                "xianlin-library",
                "xianlin-south-gate",
                "xianlin-sanhao-pavilion",
            )
        )
        assets.extend(VIDEO / "fonts" / name for name in ("heavy.otf", "medium.otf", "OFL.txt"))
        for asset in assets:
            self.assertTrue(asset.is_file(), str(asset))


if __name__ == "__main__":
    unittest.main()
