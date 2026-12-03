#!/usr/bin/env python3
"""Power Deck position receiver: Python standard library only."""
import argparse
import csv
import json
import math
import socket
import time
from collections import deque

FIELDS = ('drone_id', 'session', 'seq', 'timestamp_ms', 'x_m', 'y_m', 'z_m')


def decode_position(data):
    try:
        p = json.loads(data)
    except (ValueError, UnicodeError):
        return None
    if not isinstance(p, dict) or p.get('type') != 'position':
        return None  # Original power JSON, PDK1 fragments and ACKs may coexist.
    if (p.get('version') != 1 or p.get('simulated') is not True
            or p.get('frame') != 'LOCAL_ENU' or p.get('units') != 'm'):
        return None
    for key in ('drone_id', 'session', 'seq'):
        if type(p.get(key)) is not int or not 0 <= p[key] <= 0xffffffff:
            return None
    if type(p.get('timestamp_ms')) is not int or not 0 <= p['timestamp_ms'] <= 0x7fffffffffffffff:
        return None
    for key in ('x_m', 'y_m', 'z_m'):
        if type(p.get(key)) not in (float, int):
            return None
        try:
            if not math.isfinite(p[key]):
                return None
        except OverflowError:
            return None
    return p


class Tracker:
    def __init__(self):
        self.key = None
        self.last_seq = None
        self.last_ms = None
        self.received = self.gaps = self.reordered = 0
        self.times = deque(maxlen=26)

    def update(self, p, now):
        key = (p['session'], p['drone_id'])
        if self.key != key:
            self.__init__()
            self.key = key
        self.received += 1
        self.times.append(now)
        dt = None
        if self.last_seq is None:
            self.last_seq, self.last_ms = p['seq'], p['timestamp_ms']
        else:
            distance = (p['seq'] - self.last_seq) & 0xffffffff
            if 0 < distance < 0x80000000:
                self.gaps += distance - 1
                dt = p['timestamp_ms'] - self.last_ms
                self.last_seq, self.last_ms = p['seq'], p['timestamp_ms']
            else:
                self.reordered += 1
        elapsed = self.times[-1] - self.times[0]
        hz = (len(self.times) - 1) / elapsed if elapsed > 0 else 0.0
        return hz, dt


def main():
    ap = argparse.ArgumentParser(description='Receive simulated LOCAL_ENU positions from Power Deck')
    ap.add_argument('--board', required=True, help='C6 IP printed after got ip')
    ap.add_argument('--port', type=int, default=5005, help='PC UDP receive port (default 5005)')
    ap.add_argument('--discovery-port', type=int, default=5006)
    ap.add_argument('--csv', help='Optional output CSV path')
    args = ap.parse_args()
    if not (1 <= args.port <= 65535 and 1 <= args.discovery_port <= 65535):
        ap.error('ports must be in 1..65535')
    board_ip = socket.gethostbyname(args.board)
    tracker = Tracker()
    file = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(('0.0.0.0', args.port))
            sock.settimeout(0.2)
            if args.csv:
                file = open(args.csv, 'w', newline='', encoding='utf-8')
            writer = csv.writer(file) if file else None
            if writer:
                writer.writerow(('received_unix_s',) + FIELDS)
            hello_due = 0.0
            last_rx = last_notice = time.monotonic()
            print(f'SIMULATION ONLY | PC UDP {args.port} -> {board_ip}:{args.discovery_port}', flush=True)
            print('x=East, y=North, z=Up; metres; Ctrl+C stops. CSV is overwritten if it exists.', flush=True)
            while True:
                now = time.monotonic()
                if now >= hello_due:
                    try:
                        sock.sendto(b'PDHELLO1', (board_ip, args.discovery_port))
                    except OSError as e:
                        print(f'Heartbeat failed: {e}', flush=True)
                    hello_due = now + 1.0
                try:
                    data, source = sock.recvfrom(65535)
                except socket.timeout:
                    now = time.monotonic()
                    if now - last_rx >= 3 and now - last_notice >= 3:
                        print('No positions for 3s: check board IP, Wi-Fi, firewall and other receivers.', flush=True)
                        last_notice = now
                    continue
                if source[0] != board_ip:
                    continue
                p = decode_position(data)
                if p is None:
                    continue
                last_rx = time.monotonic()
                hz, dt = tracker.update(p, last_rx)
                print(f"seq={p['seq']:8d} t={p['timestamp_ms']:10d}ms "
                      f"xyz=({p['x_m']:7.3f}, {p['y_m']:7.3f}, {p['z_m']:6.3f})m "
                      f"rx={hz:.2f}Hz dt={dt}ms gaps={tracker.gaps} "
                      f"dup/late={tracker.reordered}", flush=True)
                if writer:
                    writer.writerow((f'{time.time():.6f}',) + tuple(p[k] for k in FIELDS))
                    file.flush()
    except KeyboardInterrupt:
        print('\nStopped.')
    finally:
        if file:
            file.close()


if __name__ == '__main__':
    main()
