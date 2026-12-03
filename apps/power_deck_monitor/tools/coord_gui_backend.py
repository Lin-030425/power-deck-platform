"""Threaded position transport shared by the desktop UI and integration tests."""
import csv
import math
import queue
import socket
import threading
import time
from pathlib import Path

from receive_coords import FIELDS, Tracker, decode_position


class Receiver(threading.Thread):
    """Owns its socket and statistics. Never touches a Tk widget."""
    def __init__(self, board_ip, port=5005, discovery_port=5006, demo=False):
        super().__init__(daemon=True, name='position-receiver')
        self.board_ip, self.port, self.discovery_port = board_ip, port, discovery_port
        self.demo = demo
        self.events = queue.Queue(maxsize=1024)
        self.stop_event = threading.Event()
        self.tracker = Tracker()
        self.ui_dropped = 0

    def emit(self, kind, **values):
        event = dict(kind=kind, **values)
        try:
            self.events.put_nowait(event)
        except queue.Full:
            # Drop the oldest UI event, never block UDP reception.
            try:
                self.events.get_nowait()
            except queue.Empty:
                pass
            self.ui_dropped += 1
            self.events.put_nowait(event)

    def packet(self, sample, now):
        previous_key, previous_seq = self.tracker.key, self.tracker.last_seq
        hz, dt = self.tracker.update(sample, now)
        reset = previous_key != self.tracker.key
        forward = reset or previous_seq is None or (
            0 < ((sample['seq'] - previous_seq) & 0xffffffff) < 0x80000000)
        self.emit('packet', sample=sample, monotonic_s=now, unix_s=time.time(),
                  hz=hz, dt=dt, forward=forward, reset=reset,
                  received=self.tracker.received, gaps=self.tracker.gaps,
                  reordered=self.tracker.reordered, ui_dropped=self.ui_dropped,
                  source='demo' if self.demo else 'device')

    def stop(self):
        self.stop_event.set()

    def run(self):
        try:
            if self.demo:
                self.run_demo()
            else:
                self.run_udp()
        except OSError as error:
            self.emit('error', message=str(error))
        finally:
            self.emit('stopped')

    def run_udp(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(('0.0.0.0', self.port))
            sock.settimeout(.10)
            self.emit('started')
            next_hello = 0.0
            warning_due = 0.0
            while not self.stop_event.is_set():
                now = time.monotonic()
                if now >= next_hello:
                    try:
                        sock.sendto(b'PDHELLO1', (self.board_ip, self.discovery_port))
                    except OSError as error:
                        if now >= warning_due:
                            self.emit('warning', message=f'心跳发送失败：{error}')
                            warning_due = now + 3.0
                    next_hello = now + 1.0
                try:
                    data, address = sock.recvfrom(65535)
                except socket.timeout:
                    continue
                if self.stop_event.is_set():
                    break
                if address[0] != self.board_ip:
                    continue
                sample = decode_position(data)
                if sample is not None:
                    self.packet(sample, time.monotonic())

    def run_demo(self):
        self.emit('started')
        seq, started, due = 0, time.monotonic(), time.monotonic()
        while not self.stop_event.is_set():
            now = time.monotonic()
            milliseconds = int((now - started) * 1000)
            angle = (milliseconds % 20000) * 2 * math.pi / 20000
            sample = dict(type='position', version=1, simulated=True, frame='LOCAL_ENU',
                          units='m', drone_id=1, session=0, seq=seq, timestamp_ms=milliseconds,
                          x_m=round(2 * math.cos(angle), 3), y_m=round(2 * math.sin(angle), 3),
                          z_m=round(1.5 + .3 * math.sin(angle), 3))
            self.packet(sample, now)
            seq += 1
            due = max(due + .2, now)
            self.stop_event.wait(max(0, due - time.monotonic()))


class CsvRecorder:
    """Record only explicitly requested samples; 'x' prevents silent overwrite."""
    def __init__(self):
        self.file = None
        self.writer = None
        self.path = None
        self.rows = 0

    def start(self, path, overwrite=False):
        if self.file is not None:
            raise RuntimeError('Recording is already active')
        self.path = Path(path)
        try:
            self.file = self.path.open('w' if overwrite else 'x', newline='', encoding='utf-8-sig')
            self.writer = csv.writer(self.file)
            self.writer.writerow(('received_unix_s', 'data_source', 'simulated') + FIELDS)
            self.file.flush()
            self.rows = 0
        except Exception:
            self.stop()
            raise

    def append(self, event):
        if self.file is not None:
            sample = event['sample']
            self.writer.writerow((f"{event['unix_s']:.6f}", event['source'], 'true') +
                                 tuple(sample[field] for field in FIELDS))
            self.file.flush()
            self.rows += 1

    def stop(self):
        file, self.file = self.file, None
        self.writer = None
        if file is not None:
            file.close()
