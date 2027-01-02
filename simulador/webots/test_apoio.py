import base64
import gzip
import json
import math
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory

from simulador.webots import apoio, analise, campeonato
from simulador.webots.fisica import DRAG
from simulador.webots.visualizar import catalog
from treinamento.planejador_tatico import Robot, World


def setup(mate, rivals=()):
    return World(Robot(1,(-.11,0.)),(0.,0.),(0.,0.),(mate,),tuple(rivals))


class Apoio(unittest.TestCase):
    def test_frenagem_e_arrasto(self):
        mate = Robot(2,(1.75,.8),(1.2,0.))
        w = setup(mate)
        plan = apoio.candidate(w,mate,(1.87,.8))
        v,t = plan.metric("speed"),plan.metric("flight_s")
        self.assertAlmostEqual(v*t-.5*DRAG*t*t,math.hypot(*plan.target))
        self.assertGreater(apoio.launch(3.),apoio.launch(1.))
        self.assertIsNone(apoio.candidate(w,mate,(.9,-.5)))
        self.assertIsNone(apoio.candidate(w,mate,(3.7,0.)))

    def test_bloqueio_estatico_e_dinamico(self):
        mate = Robot(2,(3.,0.))
        self.assertIsNone(apoio.candidate(setup(mate,[Robot(1,(1.,0.))]),mate,mate.position))
        w = setup(mate,[Robot(1,(2.8,.65))])
        self.assertFalse(apoio.clear_lane(w,mate.position,4.))
        self.assertIsNone(apoio.candidate(w,mate,mate.position,fast=True))
        self.assertIsNotNone(apoio.candidate(setup(mate),mate,mate.position,fast=True))

    def test_formacao_e_transicao(self):
        mates = tuple(Robot(i,(i-3,.8 if i%2 else -.8)) for i in range(2,6))
        world = World(Robot(1,(0.,0.)),(0.,0.),(0.,0.),mates,())
        positions = apoio.shape(world,None)
        self.assertEqual(set(positions),set(range(2,6)))
        self.assertEqual(len(set(positions.values())),4)
        self.assertEqual(sum(x<0 for x,y in positions.values()),2)
        self.assertGreater(max(apoio.shape(world,None,True).values()),max(positions.values()))
        plan = apoio.candidate(world,mates[-1],mates[-1].position)
        self.assertIsNotNone(plan)
        self.assertEqual(apoio.shape(world,plan)[5],plan.target)

    def test_sem_destino_seguro(self):
        w = setup(Robot(2,(3.,0.)),[Robot(3,(1.3,0.))])
        self.assertNotEqual(apoio.quick(w,0.,"pass",None,None).action,"pass")

    def test_painel(self):
        cases = campeonato.cases("apoio")
        self.assertEqual(len(cases),100)
        self.assertEqual(len({(c["seed"],c["kickoff"],c["policies"]["blue"]) for c in cases}),100)
        self.assertTrue(all(c["seconds"] == 300 and c["check_area"] for c in cases))
        self.assertEqual(campeonato.interval([1]*25),[.05,.05])
        with self.assertRaises(ValueError):
            campeonato.audit([], "apoio")


class Analise(unittest.TestCase):
    def test_perdas(self):
        passer = dict(event="pass",team="blue",receiver=2)
        self.assertEqual(analise.outcome(passer,dict(event="possession",team="blue",player=2)),"recebido")
        self.assertEqual(analise.outcome(passer,dict(event="possession",team="yellow",player=2)),"interceptado")
        self.assertEqual(analise.outcome(passer,dict(event="out",reason="lateral")),"lateral")
        self.assertEqual(analise.outcome(passer,dict(event="end")),"inconclusivo")

    def test_xg_sem_dados_futuros(self):
        event = dict(event="shoot",team="blue",tick=9,origin=[2.,.7])
        frames = [dict(players=[[4.,.2]]*12),dict(players=[[2.,.5]]*12)]
        self.assertEqual(analise.features(event,frames),analise.features(event,frames[:1]))
        weights = json.loads(analise.MODEL.read_text())["weights"]
        row = dict(frames=frames,events=[event,dict(event="goal",team="blue")])
        analise.annotate(row,weights)
        self.assertTrue(0<event["xg"]<1)
        self.assertEqual(event["result"],"gol")
        self.assertEqual(sum(analise.heatmap(frames)["blue"]),10)

    def test_replay_compacto_e_sob_demanda(self):
        with TemporaryDirectory() as name:
            data = Path(name)
            folder = data/"partida-liga-apoio-1-UTC"
            folder.mkdir()
            (folder/"resumo.json").write_text("{}")
            (folder/"manifesto.json").write_text('{"suite":"longa","modalidade":"liga-apoio"}')
            frames = [dict(tick=0,players=[[1.,0.]]*12)]
            row = dict(case=dict(id=0,seconds=300,policies=dict(blue="apoio",yellow="ofensivo"),seed=5),
                       score=dict(blue=0,yellow=0),events=[],frames=frames,us=[])
            (folder/"jogos.jsonl").write_text(json.dumps(row,separators=(",",":")))
            replay, = catalog(data,compact=True)
            self.assertEqual(json.loads(gzip.decompress(base64.b64decode(replay["packed"]))),frames)
            routes = {}
            header, = catalog(data,routes=routes)
            self.assertIsNone(header["frames"])
            path,index = routes[header["url"]]
            self.assertEqual(catalog(data,only=path)[index]["frames"],frames)
