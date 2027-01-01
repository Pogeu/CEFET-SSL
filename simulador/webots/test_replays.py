import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from simulador.proveniencia import revision
from simulador.webots.visualizar import catalog


class Replays(unittest.TestCase):
    def test_checkout_sem_git(self):
        with TemporaryDirectory() as folder:
            self.assertEqual(revision(Path(folder)), {"commit": None, "dirty": None})

    def test_manifestos_novos_e_antigos(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name, mode in (("v07-exibicao-1-UTC", None), ("rodada-UTC", "rodada"),
                               ("simulacao-UTC", "piloto"), ("v07-piloto-1-UTC", None)):
                path = root / name
                path.mkdir()
                manifest = {"suite": "longa"}
                if mode:
                    manifest.update(modalidade=mode, git={"commit":"0123456789","dirty":True})
                (path/"manifesto.json").write_text(json.dumps(manifest))
                (path/"resumo.json").write_text("{}")
                row = dict(case=dict(id=0,seconds=1,policies={}), events=[], frames=[], score={})
                (path/"jogos.jsonl").write_text(json.dumps(row))
            self.assertCountEqual([r["name"] for r in catalog(root)],
                                  ["V0.7 · Exibição", "01234567* · Partida 1"])
