"""Cliente síncrono da API CI do SSL Game Controller, restrito à simulação local."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
import math
from pathlib import Path
import select
import socket
import struct
import subprocess
import uuid

IMAGE = "robocupssl/ssl-game-controller@sha256:18c6b1b47fe994bdd80dd1f3b24e654a557974e46567b64d972ca40e8e8f13e2"
PORT = 10009
TEAMS = {"yellow": 1, "blue": 2}
COMMANDS = ("HALT", "STOP", "NORMAL_START", "FORCE_START",
            "PREPARE_KICKOFF_YELLOW", "PREPARE_KICKOFF_BLUE",
            "PREPARE_PENALTY_YELLOW", "PREPARE_PENALTY_BLUE",
            "DIRECT_FREE_YELLOW", "DIRECT_FREE_BLUE",
            "INDIRECT_FREE_YELLOW", "INDIRECT_FREE_BLUE",
            "TIMEOUT_YELLOW", "TIMEOUT_BLUE", "GOAL_YELLOW", "GOAL_BLUE",
            "BALL_PLACEMENT_YELLOW", "BALL_PLACEMENT_BLUE")
# Referee.Command na saída e Command.Type na entrada têm enumerações distintas.
COMMAND_TYPE = {"HALT": 1, "STOP": 2, "NORMAL_START": 3, "FORCE_START": 4,
                "DIRECT_FREE": 5, "PREPARE_KICKOFF": 7, "PREPARE_PENALTY": 8,
                "TIMEOUT": 9, "BALL_PLACEMENT": 10}


@dataclass(frozen=True)
class RefereeState:
    timestamp_us: int
    counter: int
    command: str
    restart_team: str | None
    blue: int
    yellow: int

    @property
    def playing(self) -> bool:
        return self.command in ("FORCE_START", "NORMAL_START", "DIRECT_FREE_BLUE", "DIRECT_FREE_YELLOW")


# Subconjunto de Protobuf exigido pelo protocolo CI. O Python do Webots não
# inclui o pacote protobuf. A tabela de campos está no documento de integração.
def _varint(value: int) -> bytes:
    if not 0 <= value < 2**64:
        raise ValueError("Inteiro fora da faixa do Protobuf")
    data = bytearray()
    while value >= 128:
        data.append((value & 127) | 128)
        value >>= 7
    data.append(value)
    return bytes(data)


def _uint(field: int, value: int) -> bytes:
    return _varint(field << 3) + _varint(value)


def _msg(field: int, payload: bytes) -> bytes:
    return _varint((field << 3) | 2) + _varint(len(payload)) + payload


def _float(field: int, value: float) -> bytes:
    if not math.isfinite(value):
        raise ValueError("Coordenada não finita")
    return _varint((field << 3) | 5) + struct.pack("<f", value)


def _xy(pos) -> bytes:
    return _float(1, pos[0]) + _float(2, pos[1])


def _read_varint(read) -> int:
    value = 0
    for shift in range(0, 70, 7):
        part = read(1)
        if not part:
            raise EOFError("Varint interrompido pelo árbitro")
        value |= (part[0] & 127) << shift
        if part[0] < 128:
            if value >= 2**64:
                break
            return value
    raise ValueError("Varint inválido")


def _fields(data: bytes) -> dict:
    stream = BytesIO(data)
    result = {}
    while stream.tell() < len(data):
        tag = _read_varint(stream.read)
        key, mode = tag >> 3, tag & 7
        if not key or mode not in (0, 1, 2, 5):
            raise ValueError("Chave Protobuf inválida")
        if mode == 0:
            result[key] = _read_varint(stream.read)
        else:
            length = _read_varint(stream.read) if mode == 2 else 8 if mode == 1 else 4
            if length > len(data) - stream.tell():
                raise EOFError("Campo Protobuf incompleto")
            result[key] = stream.read(length)
    return result


def _change(field: int, value: bytes) -> bytes:
    # CiInput.api_inputs -> Input.change -> Change.oneof
    return _msg(3, _msg(1, _msg(field, value)))


def _request(command: str, ball) -> bytes:
    if command not in COMMANDS:
        raise ValueError(f"Comando desconhecido: {command}")
    name, _, suffix = command.rpartition("_")
    team = TEAMS.get(suffix.lower(), 0)
    if not team:
        name = command
    if name == "GOAL":
        goal = _uint(1, team) + _msg(3, _xy(ball))
        return _change(8, _msg(1, _uint(40, 8) + _msg(8, goal) + _msg(41, b"CEFET-SSL Webots")))
    if name not in COMMAND_TYPE:
        raise ValueError(f"Comando descontinuado: {command}")
    return _change(2, _msg(1, _uint(1, COMMAND_TYPE[name]) + _uint(2, team)))


def _setup() -> bytes:
    # Tamanhos em mm para divisão B. As posições do Tracker usam metros.
    field = b"".join(_uint(k, v) for k, v in (
        (1, 9000), (2, 6000), (3, 1000), (4, 180), (5, 300),
        (8, 1000), (9, 2000), (10, 500), (11, 10), (12, 6000), (13, 160)))
    geometry = _msg(4, _msg(1, field + _float(14, 21.5) + _float(15, 90)))
    config = _change(12, _uint(1, 2) + _msg(5, _uint(1, 6)))
    yellow_positive = _change(13, _uint(1, 1) + _msg(7, _uint(1, 1)))
    behavior = _msg(1, _msg(1, b"GOAL") + _uint(2, 1))
    engine = _msg(3, _msg(3, behavior + _uint(5, 0)))
    return geometry + config + yellow_positive + engine


def _tracker(source: bytes, frame_no: int, time_ns: int, ball, robots) -> bytes:
    frame = _uint(1, frame_no) + _varint(2 << 3 | 1) + struct.pack("<d", time_ns / 1e9)
    frame += _msg(3, _msg(1, _xy(ball) + _float(3, 0)) + _float(3, 1))
    for (color, robot_id), pos in robots.items():
        if not 0 <= robot_id < 6:
            raise ValueError("O ID do robô precisa estar entre 0 e 5")
        identity = _uint(1, robot_id) + _uint(2, TEAMS[color])
        angle = pos[2] if len(pos) > 2 else (0 if color == "blue" else math.pi)
        frame += _msg(4, _msg(1, identity) + _msg(2, _xy(pos)) + _float(3, angle) + _float(6, 1))
    return _msg(2, _msg(1, source) + _msg(2, b"CEFET-SSL Webots") + _msg(3, frame))


def _parse(payload: bytes, previous: RefereeState | None) -> RefereeState:
    ref = _fields(_fields(payload)[1])
    if ref[4] >= len(COMMANDS):
        raise ValueError("Comando do árbitro não reconhecido")
    command = COMMANDS[ref[4]]
    team = None
    if command.startswith(("PREPARE_", "DIRECT_FREE_")):
        team = command.rsplit("_", 1)[1].lower()
    if command == "NORMAL_START" and previous:
        team = previous.restart_team
    return RefereeState(ref[1], ref[5], command, team, _fields(ref[8])[2], _fields(ref[7])[2])


class RefereeClient:
    """Abre uma partida por conexão, usando apenas o loopback do contêiner."""
    def __init__(self, timeout: float = 2.0):
        self.sock = socket.create_connection(("127.0.0.1", PORT), timeout=timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.reader = self.sock.makefile("rb", buffering=0)
        self.source = str(uuid.uuid4()).encode("ascii")
        self.frame_no = 0
        self.last_ns = -1
        self.state = None

    def close(self):
        self.reader.close()
        self.sock.close()

    def _receive(self) -> RefereeState:
        size = _read_varint(self.reader.read)
        if not 0 < size <= 1048576:
            raise ValueError("Tamanho inválido de CiOutput")
        data = bytearray()
        while len(data) < size:
            chunk = self.reader.read(size - len(data))
            if not chunk:
                raise EOFError("CiOutput truncado")
            data.extend(chunk)
        return _parse(bytes(data), self.state)

    def step(self, t: float, ball, robots: dict, command: str | None = None) -> RefereeState:
        """Envia uma observação e retorna o estado confirmado do jogo.

        GOAL_BLUE/YELLOW são eventos. O solicitante tem de manter a rodada
        suspensa e enviar observações até o GC confirmar o novo placar.
        """
        ns = round(t * 1e9)
        if ns <= self.last_ns:
            raise ValueError("O relógio do simulador precisa avançar")
        frame = _uint(1, ns) + _tracker(self.source, self.frame_no, ns, ball, robots)
        if self.frame_no == 0:
            frame += _setup()
        if command is not None:
            frame += _request(command, ball)
        self.sock.sendall(_varint(len(frame)) + frame)
        self.frame_no += 1
        self.last_ns = ns
        expected = command if command and not command.startswith("GOAL_") else None
        # Uma entrada pode gerar várias saídas. packet_timestamp usa relógio
        # de parede, não o relógio simulado. Esperar a confirmação do comando.
        for _ in range(64):
            self.state = self._receive()
            if expected and self.state.command != expected:
                continue
            expected = None
            quiet = 0.001 if command or self.frame_no == 1 else 0.0002
            if not select.select([self.sock], [], [], quiet)[0]:
                return self.state
        raise RuntimeError("Excesso de respostas da API CI")


@contextmanager
def controller_container():
    """Cria GC dedicado, sem interfaces externas nem portas publicadas."""
    name = "cefet-gc-" + uuid.uuid4().hex
    config = Path(__file__).resolve().parent / "arbitragem" / "ci.yaml"
    subprocess.run(["docker", "run", "--rm", "--detach", "--network=none",
                    "--mount", f"type=bind,src={config},dst=/config/ssl-game-controller.yaml,readonly",
                    "--name", name, IMAGE, "-backendOnly", "-timeAcquisitionMode", "ci",
                    "-ciAddress", f"127.0.0.1:{PORT}"],
                   check=True, stdout=subprocess.PIPE)
    try:
        yield name
    finally:
        subprocess.run(["docker", "stop", "--time", "3", name], check=False,
                       stdout=subprocess.DEVNULL, timeout=15)
