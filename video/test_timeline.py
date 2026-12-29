"""Run with `python -m unittest test_timeline` in video/. No GPU or downloads required."""

import unittest

import film
import plan
from boards import layers
from paths import ROOT, VIDEO, BOARDS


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
        assets.append(BOARDS)
        assets.extend(
            ROOT / "bookmarks" / f"{name}.svg"
            for name in ("zhanyou-wings", "ginkgo-circuit", "library-window", "xinda-tianxia")
        )
        self.assertEqual(len(list((ROOT / "postcards").glob("[01][0-9]-*.jpg"))), 16)
        self.assertEqual(len(list((ROOT / "badges").glob("[1-9]-*.png"))), 9)
        assets.extend(VIDEO / "fonts" / name for name in ("heavy.otf", "medium.otf", "OFL.txt"))
        for asset in assets:
            self.assertTrue(asset.is_file(), str(asset))

    def test_boards(self):
        wanted = [("zhanyou-totem", layer) for layer in ("copper", "mask", "silk", "back")]
        wanted += [(board, "back") for board in ("xianlin-library", "xianlin-south-gate", "xianlin-sanhao-pavilion")]
        for board, layer in wanted:
            groups = layers(board, layer)
            self.assertTrue(groups[0][0], f"{board}/{layer} starts with a clear group")
            points = [p for _, regions in groups for region in regions for contour in region for p in contour]
            self.assertGreater(len(points), 1000)
            self.assertTrue(all(-1e4 <= x <= 6109200 + 1e4 and -1e4 <= y <= 8898100 + 1e4 for x, y in points))


if __name__ == "__main__":
    unittest.main()
