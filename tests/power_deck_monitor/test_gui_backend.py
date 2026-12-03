"""UDP and recording tests for the actual GUI transport (no display required)."""
import csv
import json
from pathlib import Path
import queue
import socket
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'apps/power_deck_monitor/tools'))
from coord_gui_backend import CsvRecorder, Receiver


def take(receiver, kind, timeout=3):
    due = time.monotonic() + timeout
    while time.monotonic() < due:
        event = receiver.events.get(timeout=max(.01, due - time.monotonic()))
        if event['kind'] == kind:
            return event
    raise AssertionError(f'No event: {kind}')


def packet(seq, session=42):
    return dict(type='position', version=1, simulated=True, frame='LOCAL_ENU',
                units='m', drone_id=1, session=session, seq=seq,
                timestamp_ms=seq * 200, x_m=2.0, y_m=0.0, z_m=1.5)


class GuiTransportTest(unittest.TestCase):
    def test_udp_same_port_heartbeat_stop_and_release(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as board:
            board.bind(('127.0.0.1', 0))
            board.settimeout(3)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]
            rx = Receiver('127.0.0.1', port, board.getsockname()[1])
            rx.start()
            try:
                take(rx, 'started')
                hello, peer = board.recvfrom(64)
                self.assertEqual((hello, peer[1]), (b'PDHELLO1', port))
                board.sendto(b'not a position', peer)
                for seq in (0, 1, 3, 3, 2, 4):
                    board.sendto(json.dumps(packet(seq)).encode(), peer)
                    event = take(rx, 'packet')
                self.assertEqual((event['gaps'], event['reordered'], event['received']), (1, 2, 6))
                self.assertTrue(event['forward'])
                self.assertEqual(event['source'], 'device')
                board.sendto(json.dumps(packet(0, 100)).encode(), peer)
                event = take(rx, 'packet')
                self.assertTrue(event['reset'])
                self.assertEqual((event['gaps'], event['reordered'], event['received']), (0, 0, 1))
                self.assertEqual(board.recvfrom(64)[0], b'PDHELLO1')
            finally:
                rx.stop()
                rx.join(1)
            self.assertFalse(rx.is_alive())
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as next_receiver:
                next_receiver.bind(('0.0.0.0', port))

    def test_busy_port_reports_error_and_stops(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as busy:
            busy.bind(('0.0.0.0', 0))
            rx = Receiver('127.0.0.1', busy.getsockname()[1])
            rx.start()
            self.assertTrue(take(rx, 'error')['message'])
            rx.join(1)
            self.assertFalse(rx.is_alive())

    def test_demo_is_explicit_and_recording_preserves_source(self):
        rx = Receiver('127.0.0.1', demo=True)
        rx.start()
        try:
            first = take(rx, 'packet')
            second = take(rx, 'packet')
        finally:
            rx.stop()
            rx.join(1)
        self.assertEqual(first['source'], 'demo')
        self.assertEqual(second['sample']['seq'], 1)
        self.assertGreaterEqual(second['dt'], 170)
        self.assertLess(second['dt'], 500)
        self.assertFalse(rx.is_alive())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'coordinates.csv'
            writer = CsvRecorder()
            writer.start(path)
            writer.append(first)
            writer.append(second)
            writer.stop()
            with path.open(encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]['data_source'], 'demo')
            self.assertEqual(rows[0]['simulated'], 'true')
            self.assertEqual(rows[1]['seq'], '1')
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                writer.start(path)
            self.assertEqual(path.read_bytes(), before)
            self.assertIsNone(writer.file)

    def test_late_packets_dont_move_current_position(self):
        rx = Receiver('127.0.0.1')
        for seq, forward in zip((10, 11, 9, 11, 12), (True, True, False, False, True)):
            rx.packet(packet(seq), 10 + seq * .2)
            event = take(rx, 'packet')
            self.assertEqual(event['forward'], forward)
        self.assertEqual(event['reordered'], 2)

    def test_queue_has_bounded_memory_and_reports_overrun(self):
        rx = Receiver('127.0.0.1')
        for seq in range(1100):
            rx.packet(packet(seq), seq * .2)
        self.assertEqual(rx.events.qsize(), 1024)
        self.assertGreater(rx.ui_dropped, 0)
        last = None
        while not rx.events.empty():
            last = rx.events.get_nowait()
        self.assertGreater(last['ui_dropped'], 0)
        self.assertEqual(last['received'], 1100)


if __name__ == '__main__':
    unittest.main()
