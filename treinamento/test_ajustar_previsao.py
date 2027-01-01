"""Testes opcionais, executáveis com a .venv de calibração."""
import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "requer PyTorch opcional")
class BallFitTests(unittest.TestCase):
    def test_stop_has_no_reverse_and_zero_drag_matches_linear(self):
        import torch
        from treinamento.ajustar_previsao import errors

        # 2 m/s e 2 m/s² até parar em x=1 m, observação em t=2 s.
        data = torch.tensor([[2., 0., 1., 0., 2.]])
        params = torch.tensor([[1., 2.], [1., 0.], [0., 0.]])
        torch.testing.assert_close(errors(data, params), torch.tensor([0., 3., 1.]))

    def test_trajectory_is_rotation_invariant(self):
        import torch
        from treinamento.ajustar_previsao import errors, grid

        straight = torch.tensor([[1., 0., .4, .1, .5]])
        rotated = torch.tensor([[0., -1., .1, -.4, .5]])
        torch.testing.assert_close(errors(straight, grid(7)), errors(rotated, grid(7)))
