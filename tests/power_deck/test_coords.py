import importlib.util
import json
import csv
import socket
import sys
import time
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware/power_deck"
TOOLS = ROOT / "apps/power_deck_monitor/tools"
spec = importlib.util.spec_from_file_location('receiver', TOOLS / 'receive_coords.py')
rx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rx)


class CoordinatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            exe = str(Path(tmp) / 'fixture')
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-I' + str(FW / 'main'),
                            str(ROOT / 'tests/power_deck/coord_fixture.c'),
                            str(FW / 'main/Src/coord_protocol.c'),
                            '-lm', '-o', exe], check=True)
            cls.packets = subprocess.check_output([exe]).splitlines()

    def test_encoded_trajectory_and_timing(self):
        points = [rx.decode_position(p) for p in self.packets]
        self.assertTrue(all(points))
        self.assertEqual(len(points), 101)
        for i, p in enumerate(points):
            self.assertEqual(p['seq'], i)
            self.assertEqual(p['timestamp_ms'], i * 200)
        self.assertEqual(points[0]['x_m'], 2)
        self.assertEqual(points[25]['y_m'], 2)
        self.assertEqual(points[50]['x_m'], -2)
        self.assertEqual(points[100]['x_m'], points[0]['x_m'])

    def test_malformed_packets(self):
        for p in (b'PDK1\x00', b'{}', b'[]', b'null', b'\xff'):
            self.assertIsNone(rx.decode_position(p))
        for key, value in (('x_m', float('nan')), ('seq', True), ('session', -1),
                           ('timestamp_ms', -1), ('simulated', False),
                           ('frame', 'GPS'), ('y_m', '1.0')):
            p = json.loads(self.packets[0])
            p[key] = value
            self.assertIsNone(rx.decode_position(json.dumps(p)))

    def test_gap_reorder_restart_and_wrap(self):
        t = rx.Tracker()
        p = json.loads(self.packets[0])
        for seq in (0, 1, 3, 3, 2, 4):
            p['seq'], p['timestamp_ms'] = seq, seq * 200
            t.update(p, seq * .2)
        self.assertEqual((t.gaps, t.reordered, t.last_seq), (1, 2, 4))
        p['session'] += 1
        p['seq'] = 0xffffffff
        t.update(p, 3)
        p['seq'] = 0
        t.update(p, 3.2)
        self.assertEqual((t.gaps, t.reordered), (0, 0))

    def test_real_receiver_udp_heartbeat_and_csv(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as board:
            board.bind(('127.0.0.1', 0))
            board.settimeout(5)
            discovery_port = board.getsockname()[1]
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.bind(('127.0.0.1', 0))
                pc_port = probe.getsockname()[1]
            csv_path = Path(tmp) / 'positions.csv'
            proc = subprocess.Popen([sys.executable, str(TOOLS / 'receive_coords.py'),
                                     '--board', '127.0.0.1', '--port', str(pc_port),
                                     '--discovery-port', str(discovery_port), '--csv', str(csv_path)],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                hello, destination = board.recvfrom(64)
                self.assertEqual(hello, b'PDHELLO1')
                self.assertEqual(destination[1], pc_port)
                board.sendto(b'PDK1 invalid other stream', destination)
                for packet in self.packets[:7]:
                    board.sendto(packet, destination)
                    time.sleep(.2)
                hello, _ = board.recvfrom(64)
                self.assertEqual(hello, b'PDHELLO1')
                with csv_path.open() as capture:
                    rows = list(csv.DictReader(capture))
                self.assertEqual(len(rows), 7)
                self.assertEqual([int(r['seq']) for r in rows], list(range(7)))
            finally:
                proc.terminate()
                stdout, stderr = proc.communicate(timeout=5)
            self.assertIn('gaps=0', stdout)
            self.assertEqual(stderr, '')


if __name__ == '__main__':
    unittest.main()
