"""Perturbações reproduzíveis e treino MAPPO em lote mínimo."""
import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "requer PyTorch")
class Curriculo(unittest.TestCase):
    def test_perturbacoes(self):
        import torch
        from treinamento.mappo.arena import Arena
        a,b = (Arena(32,"cpu",309,difficulty=1.) for _ in range(2))
        self.assertTrue(torch.equal(a.drag,b.drag))
        self.assertTrue(torch.all((a.drag >= .45) & (a.drag <= .75)))
        self.assertTrue(torch.all((a.kick >= .92) & (a.kick <= 1.08)))
        self.assertGreater(a.drag.std().item(),0.)
        choices = torch.ones((32,2,3),dtype=torch.long)
        for i in range(3):
            one,two = a.step(choices),b.step(choices)
            self.assertTrue(all(torch.equal(x,y) for x,y in zip(one,two)))
        with self.assertRaises(ValueError):
            Arena(1,"cpu",309,difficulty=1.01)

    def test_atraso_sem_misturar_quadros_das_equipes(self):
        import torch
        from treinamento.mappo.arena import Arena
        env = Arena(256,"cpu",17,difficulty=1.)
        obs,_ = env.observe()
        self.assertIs(env.delayed(obs,None),obs)
        delayed = env.delayed(torch.ones_like(obs),torch.zeros_like(obs))
        self.assertTrue(torch.all(delayed[:,0]==delayed[:,1]))
        self.assertGreater(delayed.sum().item(),0)
        self.assertLess(delayed.sum().item(),obs.numel())

    def test_tres_estagios_e_rival_congelado(self):
        import torch
        from treinamento.mappo.treinar import train, network, INPUTS
        state = torch.get_num_threads()
        self.addCleanup(torch.set_num_threads,state)
        torch.set_num_threads(1)
        rival = network(INPUTS,3)
        snapshot = [p.detach().clone() for p in rival.parameters()]
        _, log = train(706,"cpu",16,3,initial=network(INPUTS,3),
                       curriculum=True,layouts=("treino","diagonal","transicao"),
                       assisted_bonus=.10,rivals=[rival],arrival_speed=3.8)
        self.assertEqual([e["stage"] for e in log],[1,2,3])
        self.assertEqual([e["layout"] for e in log],["treino","diagonal","transicao"])
        for p,old in zip(rival.parameters(),snapshot):
            self.assertFalse(p.requires_grad)
            self.assertTrue(torch.equal(p,old))
