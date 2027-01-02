import argparse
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

    def test_devolucao_pela_ponta(self):
        mate = Robot(4,(3.12,.55))
        w = World(Robot(1,(4.2,2.7)),(4.15,2.65),(0.,0.),(mate,),())
        self.assertIsNone(apoio.candidate(w,mate,mate.position,fast=True))
        plan = apoio.quick(w,0.,"pass",None,None,triangle=True)
        self.assertEqual((plan.action,plan.receiver_id),("pass",4))
        self.assertAlmostEqual(plan.metric("speed")-DRAG*plan.metric("flight_s"),3.8)

    def test_aproximacao_antes_do_chute(self):
        w = World(Robot(1,(1.9,.7)),(2.,.7),(0.,0.),(),())
        window = object()
        plan = apoio.quick(w,.2,"shoot",window,None,triangle=True)
        self.assertEqual(plan.action,"advance")
        self.assertGreater(plan.target[0],2.)
        self.assertLess(plan.target[1],.7)
        self.assertIs(apoio.quick(w,.5,"shoot",window,lambda w,x:x,triangle=True),window)

    def test_tabela_com_retorno_e_cancelamento(self):
        # Dois estados sintéticos de decisão. O segundo supõe recepção confirmada.
        ball = (0.,1.45)
        first = World(Robot(1,(-.11,1.45)),ball,(0.,0.),(Robot(2,(.42,0.)),),())
        plan = apoio.quick(first,.5,"pass",None,None,triangle=True)
        self.assertEqual((plan.action,plan.receiver_id),("pass",2))
        second = World(Robot(2,(.31,0.)),plan.target,(0.,0.),(Robot(1,(.85,.75)),),())
        back = apoio.quick(second,0.,"pass",None,None,previous=1,triangle=True)
        self.assertEqual((back.action,back.receiver_id),("pass",1))
        self.assertNotEqual(apoio.quick(second,0.,"pass",None,None,triangle=True).action,"pass")
        blocked = World(second.carrier,plan.target,(0.,0.),second.teammates,(Robot(3,(.65,.4)),))
        self.assertNotEqual(apoio.quick(blocked,0.,"pass",None,None,previous=1,triangle=True).action,"pass")

    def test_lotes_independentes(self):
        self.assertEqual(campeonato.label_for("liga-apoio",None),"liga-apoio")
        name = campeonato.batch_name("teste_2")
        self.assertEqual(campeonato.label_for("liga-apoio",name),"teste_2.liga-apoio")
        with TemporaryDirectory() as tmp:
            from unittest.mock import patch
            root = Path(tmp)
            folder = root/"execucoes"/"partida-liga-apoio-1-teste"
            folder.mkdir(parents=True)
            (folder/"resumo.json").write_text("{}")
            (folder/"manifesto.json").write_text(json.dumps(dict(cases=campeonato.cases("apoio")[:1])))
            with patch.object(campeonato,"ROOT",root):
                self.assertEqual(len(campeonato.completed("apoio")),1)
                self.assertEqual(campeonato.completed("apoio",name),{})
        for invalid in ("../a","*","", "a.b"):
            with self.assertRaises(argparse.ArgumentTypeError):
                campeonato.batch_name(invalid)

    def test_recuperacao_exige_dois_dominios_no_mesmo_lance(self):
        from simulador.webots.diagnostico import confirmed_recoveries
        goal = dict(event="goal",team="blue",tick=4,aberto=True)
        blue = dict(event="possession",team="blue")
        yellow = dict(event="possession",team="yellow")
        for first in ([yellow,dict(event="restart")],[blue],[dict(event="touch",team="yellow")]):
            self.assertFalse(confirmed_recoveries([*first,blue,goal],[goal]))
        events = [yellow,blue,goal]
        self.assertEqual(confirmed_recoveries(events,[goal]),{"blue":1})
        self.assertFalse(confirmed_recoveries(events,[dict(goal,aberto=False)]))

    def test_area_recorta_um_segundo_e_respeita_reposicao(self):
        from simulador.webots.diagnostico import area_flags
        frames = [dict(tick=t,players=[[0.,0.]]*12) for t in range(0,211,10)]
        for i in (7,8,10,19,20):
            frames[i]["players"][8] = [-3.41,.2]
        frames[12]["players"][2] = [3.8,.2]
        goal = dict(event="goal",team="yellow",tick=210,aberto=True)
        restart = dict(event="restart",tick=0)
        row = dict(frames=frames,events=[restart,dict(event="shoot",team="yellow",player=2,tick=200),goal])
        self.assertEqual(area_flags(row,[goal])[0]["samples"],3)
        restart["tick"] = 101
        self.assertEqual(area_flags(row,[goal])[0]["first_hit"],190)
        self.assertEqual(area_flags(row,[dict(goal,aberto=False)]),[])

    def test_falha_nao_cancela_outros_casos(self):
        from unittest.mock import patch
        cases = campeonato.cases("triangulo")[:4]
        with patch.object(campeonato,"execute",side_effect=[RuntimeError("interrupção"),1,2,3]) as run:
            with patch("builtins.print"), self.assertRaisesRegex(RuntimeError,"40001, 0"):
                campeonato.run_pending(cases,"teste",1)
        self.assertEqual([call.args[0] for call in run.call_args_list],cases)

    def test_confirmacao_triangulo(self):
        cases = campeonato.cases("triangulo")
        seeds = set(campeonato.seeds_for("triangulo"))
        self.assertEqual(seeds,set(range(40001,65001,1000)))
        self.assertTrue(seeds.isdisjoint((*campeonato.SEEDS,31001,32001,33001)))
        self.assertEqual(len(cases),100)
        for seed in seeds:
            self.assertEqual({(c["kickoff"],c["policies"]["blue"])
                              for c in cases if c["seed"]==seed},
                             {(k,b) for k in ("blue","yellow") for b in ("triangulo","ofensivo")})
        self.assertTrue(all(c["seconds"]==300 and c["check_area"] for c in cases))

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
