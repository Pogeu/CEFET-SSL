"""Contrato do cliente sem Docker. Para o teste integral, execute arbitro_experimento."""
from io import BytesIO
import math
import struct
import unittest

from simulador.webots import arbitro as gc


def response(command, blue=0, yellow=0):
    # Referee contém outros campos opcionais e obrigatórios que o cliente não lê.
    ref = (gc._uint(1, 75000) + gc._uint(4, command) + gc._uint(5, 19)
           + gc._msg(7, gc._uint(2, yellow)) + gc._msg(8, gc._uint(2, blue)))
    return gc._msg(1, ref)


class RefereeTests(unittest.TestCase):
    def test_full_stop_and_timeout(self):
        for number in (0, 1, 12, 13, 16, 17):
            with self.subTest(number=number):
                state = gc._parse(response(number, 1, 2), None)
                self.assertFalse(state.playing)
                self.assertEqual((state.blue, state.yellow), (1, 2))

    def test_restart_keeps_team_until_a_new_command(self):
        preparation = gc._parse(response(5), None)
        self.assertEqual(preparation.restart_team, "blue")
        self.assertFalse(preparation.playing)
        restart = gc._parse(response(2), preparation)
        self.assertTrue(restart.playing)
        self.assertEqual(restart.restart_team, "blue")
        self.assertIsNone(gc._parse(response(1), restart).restart_team)
        direct = gc._parse(response(8), restart)
        self.assertTrue(direct.playing)
        self.assertEqual(direct.restart_team, "yellow")

    def test_outgoing_command_and_incoming_command_have_distinct_enums(self):
        # CiInput.api_inputs(3) -> Input.change(1) -> new_command_change(2)
        # -> command(1) -> type(1), for_team(2).
        record = gc._request("PREPARE_KICKOFF_BLUE", (0, 0))
        for key in (3, 1, 2, 1):
            record = gc._fields(record)[key]
        self.assertEqual(gc._fields(record), {1: 7, 2: 2})
        self.assertEqual(gc._parse(response(5), None).command, "PREPARE_KICKOFF_BLUE")

    def test_goal_is_a_game_event(self):
        record = gc._request("GOAL_YELLOW", (-4.55, 0))
        for key in (3, 1, 8, 1):
            record = gc._fields(record)[key]
        event = gc._fields(record)
        self.assertEqual(event[40], 8)
        self.assertEqual(gc._fields(event[8])[1], 1)

    def test_geometry_uses_millimetres_and_tracker_uses_metres(self):
        field = gc._fields(gc._fields(gc._fields(gc._setup())[4])[1])
        self.assertEqual([field[k] for k in (1, 2, 3, 12)], [9000, 6000, 1000, 6000])
        self.assertEqual(struct.unpack("<f", field[14])[0], 21.5)
        packet = gc._tracker(b"test", 12, 500000000, (1.25, -2), {("blue", 3): (0, 0)})
        frame = gc._fields(gc._fields(gc._fields(packet)[2])[3])
        point = gc._fields(gc._fields(frame[3])[1])
        self.assertEqual(struct.unpack("<f", point[1])[0], 1.25)
        self.assertEqual(struct.unpack("<d", frame[2])[0], 0.5)

    def test_invalid_command_and_coordinates_are_rejected(self):
        with self.assertRaises(ValueError):
            gc._request("RUN", (0, 0))
        with self.assertRaises(ValueError):
            gc._parse(response(255), None)
        with self.assertRaises(ValueError):
            gc._tracker(b"test", 1, 0, (math.nan, 0), {})
        with self.assertRaises(ValueError):
            gc._tracker(b"test", 1, 0, (0, 0), {("yellow", 6): (1, 2)})

    def test_truncated_or_excessive_response_is_rejected(self):
        client = gc.RefereeClient.__new__(gc.RefereeClient)
        client.reader = BytesIO(b"\x03ab")
        with self.assertRaises(EOFError):
            client._receive()
        client.reader = BytesIO(gc._varint(1048577))
        with self.assertRaises(ValueError):
            client._receive()
        with self.assertRaises(EOFError):
            gc._fields(b"\x0a\x01")
        with self.assertRaises(ValueError):
            gc._read_varint(BytesIO(b"\x80" * 10).read)

    def test_split_message_and_non_monotonic_time(self):
        class SplitBuffer(BytesIO):
            def read(self, size=-1):
                return super().read(min(2, size))

        data = response(3)
        client = gc.RefereeClient.__new__(gc.RefereeClient)
        client.reader = SplitBuffer(gc._varint(len(data)) + data)
        client.state = None
        self.assertEqual(client._receive().command, "FORCE_START")
        client.last_ns = 16000000
        with self.assertRaises(ValueError):
            client.step(0.016, (0, 0), {})
