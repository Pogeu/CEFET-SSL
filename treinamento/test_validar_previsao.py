import unittest

from treinamento.validar_previsao import evaluate


def trajectory(duration, moving=True):
    return [{"ms": t, "bolas": [{"x": t if moving else 0, "y": 0}]}
            for t in range(0, duration + 1, 50)]


class ForecastTests(unittest.TestCase):
    def test_linear_motion_and_shared_origins(self):
        result = evaluate(trajectory(18000))
        self.assertEqual(result["windows"], {0: 106, 6000: 106})
        self.assertEqual(result["jumps_ms"], [])
        for row in result["summary"]:
            self.assertEqual(row["n"], 212)
            self.assertEqual(row["base_mm"], row["mean_dt"])
            self.assertEqual(row["linear_mm"], 0)
            self.assertEqual(row["windows_improved"], 2)

    def test_stationary_ball_does_not_count_as_a_forecast(self):
        with self.assertRaisesRegex(ValueError, "Sem amostras"):
            evaluate(trajectory(6000, moving=False))

    def test_missing_future_cannot_cross_a_window_boundary(self):
        frames = trajectory(12000)
        frames = [f for f in frames if f["ms"] < 5400 or f["ms"] >= 6000]
        result = evaluate(frames)
        self.assertEqual(result["windows"], {0: 94, 6000: 106})
        self.assertEqual({row["n"] for row in result["summary"]}, {200})
