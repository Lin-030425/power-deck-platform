"""Power Deck desktop dashboard. Only Tkinter and Python's standard library."""
import argparse
from collections import deque
from datetime import datetime
import ipaddress
import math
import queue
import sys
import time
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

from coord_gui_backend import CsvRecorder, Receiver

BG = '#F1F5F9'
NAVY = '#15243B'
TEXT = '#172B46'
MUTED = '#718096'
BORDER = '#E0E7EF'
TEAL = '#087F80'
BLUE = '#3876D3'
AMBER = '#BB781A'


def paint_xy(canvas, points, family='Arial'):
    """Render the same XY view on resize and data changes. Equal scales on both axes."""
    canvas.delete('all')
    w, h = canvas.winfo_width(), canvas.winfo_height()
    if w < 30 or h < 30:
        return
    left, right, top, bottom = 58, w - 34, 20, h - 44
    extent = max(3, math.ceil(max((max(abs(p[1]), abs(p[2])) for p in points), default=2) * 1.15))
    scale = min(right - left, bottom - top) / (2 * extent)
    cx, cy = (left + right) / 2, (top + bottom) / 2
    def xy(x, y):
        return cx + x * scale, cy - y * scale
    for i in range(-3, 4):
        value = i * extent / 3
        x, y = xy(value, value)
        color = '#45566C' if i == 0 else '#29394F'
        canvas.create_line(x, cy - extent * scale, x, cy + extent * scale, fill=color, dash=(3, 5))
        canvas.create_line(cx - extent * scale, y, cx + extent * scale, y, fill=color, dash=(3, 5))
        canvas.create_text(x, cy + extent * scale + 17, text=f'{value:g}', fill='#90A2B9', font=(family, 10))
        canvas.create_text(cx - extent * scale - 14, y, text=f'{value:g}', fill='#90A2B9', anchor='e', font=(family, 10))
    canvas.create_text(right, h - 14, text='X / 东 (m)', anchor='e', fill='#BDCCDE', font=(family, 10))
    canvas.create_text(left - 38, 9, text='Y / 北 (m)', anchor='w', fill='#BDCCDE', font=(family, 10))
    if len(points) > 1:
        coords = [v for p in points for v in xy(p[1], p[2])]
        canvas.create_line(*coords, fill='#46CDB6', width=2.5, capstyle='round', joinstyle='round')
    canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill='#90A2B9', outline='')
    if points:
        x, y = xy(points[-1][1], points[-1][2])
        canvas.create_oval(x - 12, y - 12, x + 12, y + 12, outline='#286D6C', width=2)
        canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill='#77F0D8', outline='#D6FFF4', width=1.5)
    else:
        canvas.create_text(cx, cy - 34, text='等待第一条坐标', fill='#BDCCDE', font=(family, 13))


def paint_height(canvas, points, family='Arial'):
    canvas.delete('all')
    w, h = canvas.winfo_width(), canvas.winfo_height()
    if w < 30 or h < 30:
        return
    left, right, top, bottom = 45, w - 20, 16, h - 29
    values = [p[3] for p in points]
    low = min(0, math.floor(min(values, default=0)))
    high = max(3, math.ceil(max(values, default=3)))
    for i in range(4):
        value = low + (high - low) * i / 3
        y = bottom - (bottom - top) * i / 3
        canvas.create_line(left, y, right, y, fill='#E5EBF2')
        canvas.create_text(left - 9, y, anchor='e', text=f'{value:g}', fill=MUTED, font=(family, 9))
    canvas.create_text(left, h - 10, text='60 秒前', fill=MUTED, anchor='w', font=(family, 9))
    canvas.create_text(right, h - 10, text='现在', fill=MUTED, anchor='e', font=(family, 9))
    if points:
        latest = points[-1][0]
        coords = []
        for p in points:
            x = right - (latest - p[0]) / 60 * (right - left)
            y = bottom - (p[3] - low) / (high - low) * (bottom - top)
            coords.extend((x, y))
        if len(coords) >= 4:
            canvas.create_polygon(coords[0], bottom, *coords, coords[-2], bottom, fill='#E8F0FD', outline='')
            canvas.create_line(*coords, fill=BLUE, width=2, joinstyle='round')
        x, y = coords[-2:]
        canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=BLUE, outline='')


class Dashboard:
    def __init__(self, root, board='192.168.1.105', port=5005, discovery_port=5006, demo=False):
        self.root = root
        self.worker = None
        self.stopping = False
        self.closing = False
        self.last_event = None
        self.last_rx = None
        self.connected_at = None
        self.is_demo = False
        self.points = deque(maxlen=600)
        self.recorder = CsvRecorder()
        self.record_error = None
        self.row_counter = 0
        families = set(tkfont.families(root))
        self.family = next((f for f in ('PingFang SC', 'Microsoft YaHei UI', 'Noto Sans CJK SC', 'Arial') if f in families), 'TkDefaultFont')
        self.mono = next((f for f in ('Menlo', 'Consolas', 'DejaVu Sans Mono') if f in families), self.family)
        self.font = (self.family, 11)
        root.title('Power Deck · 无人机坐标监测')
        root.geometry('1200x900')
        root.minsize(1050, 840)
        root.configure(bg=BG)
        root.option_add('*Font', self.font)
        root.protocol('WM_DELETE_WINDOW', self.close)
        if sys.platform == 'darwin':
            root.tk.createcommand('::tk::mac::Quit', self.close)
        self.board = tk.StringVar(value=board)
        self.port = tk.StringVar(value=str(port))
        self.discovery_port = tk.StringVar(value=str(discovery_port))
        self.status = tk.StringVar(value='未连接')
        self.message = tk.StringVar(value='输入板卡串口 got ip 显示的 IP，点击“连接板卡”。也可先查看本地演示。')
        self.mode_text = tk.StringVar(value='板卡仿真坐标 · LOCAL ENU · 米')
        self.metric = {k: tk.StringVar(value='—') for k in ('x', 'y', 'z', 'hz')}
        self.period_text = tk.StringVar(value='目标 5 Hz  /  200 ms')
        self.details = {key: tk.StringVar(value='—') for key in ('received', 'seq', 'time', 'gaps', 'late', 'session')}
        self.record_text = tk.StringVar(value='未记录 · CSV')
        self.style()
        self.build()
        self.log('窗口已就绪。所有坐标为仿真数据，未校准到真实位置。')
        self.root.after(50, self.poll)
        if demo:
            self.root.after(250, lambda: self.connect(True))

    def style(self):
        s = ttk.Style(self.root)
        s.theme_use('clam')
        s.configure('TEntry', padding=8, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                    fieldbackground='white', foreground=TEXT, insertcolor=TEXT)
        s.configure('TButton', font=(self.family, 11), padding=(14, 9), borderwidth=0,
                    background='#EAF0F5', foreground=TEXT)
        s.map('TButton', background=[('active', '#DDE7EF'), ('disabled', '#F1F4F7')],
              foreground=[('disabled', '#A3AFBC')])
        s.configure('Primary.TButton', background=TEAL, foreground='white')
        s.map('Primary.TButton', background=[('active', '#086B6B'), ('disabled', '#B9D6D6')],
              foreground=[('disabled', '#F0F7F7')])
        s.configure('Demo.TButton', background='#FFF3DC', foreground='#8F5D13')
        s.map('Demo.TButton', background=[('active', '#FBE8C0'), ('disabled', '#F5F2ED')])
        s.configure('Treeview', font=(self.mono, 10), rowheight=25, background='white',
                    fieldbackground='white', foreground=TEXT, borderwidth=0)
        s.configure('Treeview.Heading', font=(self.family, 10), background='#F3F6FA',
                    foreground=MUTED, padding=(8, 6), relief='flat')
        s.map('Treeview', background=[('selected', '#DCEEF1')], foreground=[('selected', TEXT)])
        s.configure('TNotebook', background='white', borderwidth=0)
        s.configure('TNotebook.Tab', font=(self.family, 10), padding=(16, 7), background='#F1F5F9')
        s.map('TNotebook.Tab', background=[('selected', 'white')], foreground=[('selected', TEAL)])

    def label(self, parent, text='', fg=TEXT, bg='white', size=11, weight='normal', **kw):
        return tk.Label(parent, text=text, fg=fg, bg=bg, font=(self.family, size, weight), **kw)

    def panel(self, parent, **kw):
        return tk.Frame(parent, bg='white', highlightbackground=BORDER, highlightthickness=1, **kw)

    def build(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(3, weight=1)
        header = tk.Frame(self.root, bg=NAVY, height=72)
        header.grid(row=0, column=0, sticky='ew')
        header.grid_propagate(False)
        logo = tk.Canvas(header, width=44, height=44, bg=NAVY, highlightthickness=0)
        logo.place(x=24, y=14)
        logo.create_oval(1, 1, 43, 43, fill='#224B5B', outline='')
        logo.create_text(22, 22, text='PD', fill='#7BF0D7', font=(self.mono, 14, 'bold'))
        self.label(header, 'Power Deck', fg='white', bg=NAVY, size=21, weight='bold').place(x=80, y=7)
        self.label(header, '无人机坐标监测  /  POSITION MONITOR', fg='#9FB2CA', bg=NAVY, size=10).place(x=82, y=40)
        self.state_badge = self.label(header, textvariable=self.status, fg='#C5D2E1', bg='#293C54', size=11, padx=16, pady=7)
        self.state_badge.place(relx=1, x=-24, y=18, anchor='ne')

        controls = self.panel(self.root)
        controls.grid(row=1, column=0, sticky='ew', padx=24, pady=(14, 10))
        controls.columnconfigure(8, weight=1)
        for col, text in ((0, '板卡 IP'), (2, '电脑端口'), (4, '板卡端口')):
            self.label(controls, text, fg=MUTED, size=10).grid(row=0, column=col, sticky='w', padx=(16 if col == 0 else 12, 6), pady=12)
        self.ip_entry = ttk.Entry(controls, textvariable=self.board, width=17)
        self.ip_entry.grid(row=0, column=1, pady=12)
        self.port_entry = ttk.Entry(controls, textvariable=self.port, width=6)
        self.port_entry.grid(row=0, column=3, pady=12)
        self.discovery_entry = ttk.Entry(controls, textvariable=self.discovery_port, width=6)
        self.discovery_entry.grid(row=0, column=5, pady=12)
        self.connect_button = ttk.Button(controls, text='连接板卡', style='Primary.TButton', command=self.connect)
        self.connect_button.grid(row=0, column=6, padx=(18, 6), pady=12)
        self.disconnect_button = ttk.Button(controls, text='断开', command=self.disconnect, state='disabled')
        self.disconnect_button.grid(row=0, column=7, padx=(0, 6), pady=12)
        self.demo_button = ttk.Button(controls, text='本地演示', style='Demo.TButton', command=lambda: self.connect(True))
        self.demo_button.grid(row=0, column=9, padx=(6, 16), pady=12)
        self.ip_entry.bind('<Return>', lambda _: self.connect())

        metrics = tk.Frame(self.root, bg=BG)
        metrics.grid(row=2, column=0, sticky='ew', padx=24, pady=(0, 12))
        for i, (key, title, sub, color, unit) in enumerate((
            ('x', 'X  /  东向坐标', '局部坐标 · 正方向向东', BLUE, 'm'),
            ('y', 'Y  /  北向坐标', '局部坐标 · 正方向向北', TEAL, 'm'),
            ('z', 'Z  /  高度', '局部坐标 · 正方向向上', AMBER, 'm'),
            ('hz', '实时接收频率', '', '#7258B2', 'Hz'))):
            metrics.columnconfigure(i, weight=1, uniform='metric')
            card = self.panel(metrics)
            card.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 10, 0))
            tk.Frame(card, bg=color, width=3).pack(side='left', fill='y')
            inner = tk.Frame(card, bg='white')
            inner.pack(fill='both', expand=True, padx=16, pady=10)
            self.label(inner, title, fg=MUTED, size=10).pack(anchor='w')
            line = tk.Frame(inner, bg='white')
            line.pack(fill='x', pady=(5, 3))
            tk.Label(line, textvariable=self.metric[key], font=(self.mono, 27, 'bold'), fg=TEXT, bg='white').pack(side='left')
            self.label(line, unit, fg=MUTED, size=11).pack(side='left', padx=(7, 0), pady=(16, 0))
            if key == 'hz':
                self.label(inner, textvariable=self.period_text, fg=MUTED, size=9).pack(anchor='w')
            else:
                self.label(inner, sub, fg=MUTED, size=9).pack(anchor='w')

        body = tk.Frame(self.root, bg=BG)
        body.grid(row=3, column=0, sticky='nsew', padx=24)
        body.columnconfigure(0, weight=3, uniform='plots')
        body.columnconfigure(1, weight=2, uniform='plots')
        body.rowconfigure(0, weight=1)
        xy_panel = tk.Frame(body, bg=NAVY, highlightthickness=0)
        xy_panel.grid(row=0, column=0, sticky='nsew', padx=(0, 12))
        xy_panel.columnconfigure(0, weight=1)
        xy_panel.rowconfigure(1, weight=1)
        title = tk.Frame(xy_panel, bg=NAVY)
        title.grid(row=0, column=0, sticky='ew', padx=20, pady=(16, 4))
        self.label(title, '平面轨迹', fg='white', bg=NAVY, size=13, weight='bold').pack(side='left')
        self.label(title, '● 当前坐标   ━ 最近 60 秒', fg='#8CBFAF', bg=NAVY, size=9).pack(side='right')
        self.xy_canvas = tk.Canvas(xy_panel, bg=NAVY, highlightthickness=0, height=230)
        self.xy_canvas.grid(row=1, column=0, sticky='nsew', padx=(10, 10), pady=(0, 8))
        self.xy_canvas.bind('<Configure>', lambda _: self.redraw())

        right = tk.Frame(body, bg=BG)
        right.grid(row=0, column=1, sticky='nsew')
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        height = self.panel(right)
        height.grid(row=0, column=0, sticky='nsew', pady=(0, 10))
        self.label(height, '高度变化', size=12, weight='bold').pack(anchor='w', padx=16, pady=(12, 0))
        self.height_canvas = tk.Canvas(height, height=100, bg='white', highlightthickness=0)
        self.height_canvas.pack(fill='both', expand=True, padx=8, pady=(2, 6))
        self.height_canvas.bind('<Configure>', lambda _: self.redraw())
        diagnostics = self.panel(right)
        diagnostics.grid(row=1, column=0, sticky='ew')
        for row, (left_key, left_label, right_key, right_label) in enumerate((
            ('received', '已接收', 'gaps', '序号缺口'),
            ('seq', '采样序号', 'late', '重复 / 迟到'),
            ('time', '板端时间', 'session', '会话 ID'))):
            for col, key, label in ((0, left_key, left_label), (2, right_key, right_label)):
                self.label(diagnostics, label, fg=MUTED, size=9).grid(row=row, column=col, sticky='w', padx=(14, 4), pady=6)
                self.label(diagnostics, textvariable=self.details[key], size=10).grid(row=row, column=col + 1, sticky='e', padx=(0, 14), pady=6)
        diagnostics.columnconfigure(1, weight=1)
        diagnostics.columnconfigure(3, weight=1)

        lower = self.panel(self.root)
        lower.grid(row=4, column=0, sticky='ew', padx=24, pady=(12, 0))
        toolbar = tk.Frame(lower, bg='white')
        toolbar.pack(fill='x', padx=14, pady=(9, 5))
        self.mode_label = self.label(toolbar, textvariable=self.mode_text, fg=TEAL, size=10)
        self.mode_label.pack(side='left')
        self.record_button = ttk.Button(toolbar, text='开始记录 CSV', command=self.toggle_record, state='disabled')
        self.record_button.pack(side='right', padx=(8, 0))
        ttk.Button(toolbar, text='清空视图', command=self.clear_view).pack(side='right')
        self.label(toolbar, textvariable=self.record_text, fg=MUTED, size=9).pack(side='right', padx=12)
        tabs = ttk.Notebook(lower)
        tabs.pack(fill='x', padx=10, pady=(0, 9))
        recent = tk.Frame(tabs, bg='white')
        logs = tk.Frame(tabs, bg='white')
        tabs.add(recent, text='最近坐标')
        tabs.add(logs, text='连接日志')
        columns = ('seq', 'time', 'x', 'y', 'z', 'dt')
        self.table = ttk.Treeview(recent, columns=columns, show='headings', height=3, selectmode='browse')
        for key, title in zip(columns, ('序号', '板端时间 (s)', 'X / 东 (m)', 'Y / 北 (m)', 'Z / 高 (m)', '间隔 (ms)')):
            self.table.heading(key, text=title)
            self.table.column(key, width=100, anchor='center', stretch=True)
        self.table.pack(fill='x', expand=True)
        self.table.tag_configure('alternate', background='#F7F9FC')
        self.log_text = tk.Text(logs, height=4, bg='#FAFBFD', fg=MUTED, font=(self.family, 10),
                                relief='flat', padx=12, pady=4, state='disabled', wrap='word')
        self.log_text.pack(fill='both', expand=True)
        footer = tk.Frame(self.root, bg=BG)
        footer.grid(row=5, column=0, sticky='ew', padx=24, pady=(8, 12))
        self.message_label = self.label(footer, textvariable=self.message, fg=MUTED, bg=BG, size=10, anchor='w')
        self.message_label.pack(fill='x')

    def log(self, text):
        self.log_text.configure(state='normal')
        self.log_text.insert('end', datetime.now().strftime('%H:%M:%S') + '  ' + text + '\n')
        lines = int(self.log_text.index('end-1c').split('.')[0])
        if lines > 200:
            self.log_text.delete('1.0', f'{lines - 200}.0')
        self.log_text.see('end')
        self.log_text.configure(state='disabled')

    def set_status(self, text, color='normal'):
        self.status.set(text)
        colors = {'normal': ('#C5D2E1', '#293C54'), 'ok': ('#88E9CF', '#204B4B'),
                  'warn': ('#FFDF9A', '#57472F'), 'error': ('#FFB8B8', '#633E48')}
        foreground, background = colors[color]
        self.state_badge.configure(fg=foreground, bg=background)

    def set_controls(self, active):
        state = 'disabled' if active else 'normal'
        for widget in (self.ip_entry, self.port_entry, self.discovery_entry,
                       self.connect_button, self.demo_button):
            widget.configure(state=state)
        self.disconnect_button.configure(state='normal' if active else 'disabled')
        self.record_button.configure(state='normal' if active else 'disabled')

    def connect(self, demo=False):
        if self.worker is not None or self.closing:
            return
        try:
            address = str(ipaddress.IPv4Address(self.board.get().strip())) if not demo else '127.0.0.1'
            port, discovery = (5005, 5006) if demo else (int(self.port.get()), int(self.discovery_port.get()))
            if not 1 <= port <= 65535 or not 1 <= discovery <= 65535:
                raise ValueError
        except (ValueError, ipaddress.AddressValueError):
            messagebox.showerror('连接参数有误', '请输入板卡的有效 IPv4 地址，端口范围为 1–65535。', parent=self.root)
            return
        self.reset_data()
        self.is_demo = demo
        self.stopping = False
        self.connected_at = time.monotonic()
        self.mode_text.set('本地演示 · 数据由电脑生成 · 未连接板卡' if demo else '板卡仿真坐标 · LOCAL ENU · 米')
        self.mode_label.configure(fg=AMBER if demo else TEAL)
        self.set_status('本地演示' if demo else '正在连接…', 'warn' if demo else 'normal')
        self.message.set('本地演示仅用于预览界面，不代表板卡通信成功。' if demo else
                         f'正在等待 {address} 的坐标；每秒自动发送心跳。')
        self.worker = Receiver(address, port, discovery, demo)
        self.set_controls(True)
        self.log('启动本地演示，未连接任何板卡。' if demo else f'监听电脑 UDP {port}，向 {address}:{discovery} 发送心跳。')
        self.worker.start()

    def disconnect(self):
        if self.worker is None or self.stopping:
            return
        self.stopping = True
        self.stop_record()
        self.worker.stop()
        self.disconnect_button.configure(state='disabled')
        self.record_button.configure(state='disabled')
        self.set_status('正在断开…')

    def finish_disconnect(self):
        self.worker = None
        self.stopping = False
        self.stop_record()
        self.set_controls(False)
        self.set_status('未连接')
        self.metric['hz'].set('—')
        self.message.set('已断开，最后一条坐标保留在窗口中。重新连接将开始新的统计。')
        self.log('接收已停止，端口已释放。')

    def toggle_record(self):
        if self.recorder.file:
            self.stop_record()
            return
        if self.worker is None or self.stopping:
            return
        path = filedialog.asksaveasfilename(parent=self.root, title='保存坐标 CSV', defaultextension='.csv',
                    initialfile=f"PowerDeck_{'DEMO_' if self.is_demo else ''}{datetime.now():%Y%m%d_%H%M%S}.csv",
                    filetypes=[('CSV 表格', '*.csv')], confirmoverwrite=False)
        if not path:
            return
        if self.worker is None or self.stopping or self.closing or not self.worker.is_alive():
            return
        try:
            self.start_record(path)
        except FileExistsError:
            messagebox.showerror('文件已存在', '请选择新文件名，避免覆盖已有记录。', parent=self.root)
        except OSError as error:
            messagebox.showerror('无法记录', str(error), parent=self.root)

    def start_record(self, path):
        self.recorder.start(path)
        self.record_error = None
        self.record_button.configure(text='停止记录')
        self.record_text.set('● 记录中 · 0 条')
        self.log(f'开始记录 CSV：{path}')

    def stop_record(self):
        if self.recorder.file is None:
            return
        rows, path = self.recorder.rows, self.recorder.path
        try:
            self.recorder.stop()
        except OSError as error:
            self.record_error = str(error)
            self.log(f'关闭 CSV 失败：{error}')
        self.record_button.configure(text='开始记录 CSV')
        if self.record_error:
            self.record_text.set('保存不完整 · 见连接日志')
            self.log(f'记录异常，请核对文件：{path}')
        else:
            self.record_text.set(f'已保存 · {rows} 条')
            self.log(f'记录结束，{rows} 条：{path}')

    def reset_data(self):
        self.points.clear()
        self.table.delete(*self.table.get_children())
        self.last_event = None
        self.last_rx = None
        for variable in (*self.metric.values(), *self.details.values()):
            variable.set('—')
        self.period_text.set('目标 5 Hz  /  200 ms')
        self.redraw()

    def clear_view(self):
        self.points.clear()
        self.table.delete(*self.table.get_children())
        self.redraw()
        self.message.set('已清空轨迹和最近坐标；接收统计及 CSV 记录继续。')

    def handle_packet(self, event):
        self.last_rx = event['monotonic_s']
        sample = event['sample']
        if event['reset']:
            self.points.clear()
            self.table.delete(*self.table.get_children())
            self.log(f"新会话：drone={sample['drone_id']}，session={sample['session']}，统计重新开始。")
        if event['forward']:
            self.last_event = event
            for key in ('x', 'y', 'z'):
                self.metric[key].set(f"{sample[key + '_m']:.3f}")
            self.points.append((event['monotonic_s'], sample['x_m'], sample['y_m'], sample['z_m']))
            cutoff = event['monotonic_s'] - 60
            while self.points and self.points[0][0] < cutoff:
                self.points.popleft()
            self.details['seq'].set(str(sample['seq']))
            self.details['time'].set(f"{sample['timestamp_ms'] / 1000:.2f} s")
            self.details['session'].set(f"{sample['session']:08X}")
        self.metric['hz'].set(f"{event['hz']:.2f}")
        self.period_text.set(f"采样间隔 {event['dt']} ms" if event['dt'] is not None else '正在计算采样间隔…')
        self.details['received'].set(str(event['received']))
        self.details['gaps'].set(str(event['gaps']))
        self.details['late'].set(str(event['reordered']))
        self.row_counter += 1
        self.table.insert('', 0, values=(sample['seq'], f"{sample['timestamp_ms'] / 1000:.3f}",
                    f"{sample['x_m']:.3f}", f"{sample['y_m']:.3f}", f"{sample['z_m']:.3f}",
                    event['dt'] if event['dt'] is not None else '—'),
                    tags=('alternate',) if self.row_counter % 2 == 0 else ())
        children = self.table.get_children()
        for item in children[100:]:
            self.table.delete(item)
        if self.recorder.file:
            try:
                self.recorder.append(event)
                self.record_text.set(f'● 记录中 · {self.recorder.rows} 条')
            except (OSError, ValueError) as error:
                self.record_error = str(error)
                self.log(f'CSV 写入失败：{error}')
                self.message.set(f'CSV 写入失败，接收继续：{error}')
                self.stop_record()
                self.record_text.set('记录失败 · 见连接日志')
        if self.record_error:
            self.message.set(f'CSV 保存异常，接收继续：{self.record_error}')
        elif event['ui_dropped']:
            self.message.set('界面处理积压，部分数据未显示或写入 CSV。请停止其他高负载操作。')
        else:
            self.message.set('本地演示 · 未连接板卡 · CSV 中 data_source=demo。' if self.is_demo else
                             f"正在接收板卡仿真坐标 · 无人机 {sample['drone_id']} · 所有坐标单位为米。")
        self.set_status('本地演示 · 运行中' if self.is_demo else '正在接收 · 5 Hz 目标', 'warn' if self.is_demo else 'ok')

    def redraw(self):
        if hasattr(self, 'xy_canvas'):
            paint_xy(self.xy_canvas, self.points, self.family)
        if hasattr(self, 'height_canvas'):
            paint_height(self.height_canvas, self.points, self.family)

    def poll(self):
        dirty = False
        worker = self.worker
        if worker is not None:
            for _ in range(250):
                try:
                    event = worker.events.get_nowait()
                except queue.Empty:
                    break
                kind = event['kind']
                if kind == 'packet' and not self.stopping:
                    self.handle_packet(event)
                    dirty = True
                elif kind == 'started' and not self.stopping:
                    if not self.is_demo:
                        self.set_status('等待数据…', 'warn')
                elif kind in ('warning', 'error'):
                    text = event['message']
                    if kind == 'error':
                        text = '接收启动失败：' + text + '。请检查端口是否被终端接收程序或旧 GUI 占用。'
                    self.message.set(text)
                    self.log(text)
                    self.set_status('连接异常', 'error')
                elif kind == 'stopped' and not worker.is_alive():
                    # Final state below also handles the tiny event/thread-exit race.
                    pass
            if not worker.is_alive() and worker.events.empty():
                was_error = not self.stopping
                saved_message = self.message.get()
                self.finish_disconnect()
                if was_error:
                    self.message.set(saved_message)
                    self.set_status('连接异常', 'error')
            elif not self.stopping and not self.is_demo:
                age = time.monotonic() - (self.last_rx or self.connected_at)
                if age > 3:
                    self.set_status('数据超时' if self.last_rx else '等待板卡数据', 'warn')
                    self.metric['hz'].set('0.00')
                    self.message.set('3 秒未收到坐标：检查板卡 IP、Wi-Fi、防火墙；关闭其他接收程序后等待 5 秒。')
        if dirty:
            self.redraw()
        if self.closing and self.worker is None:
            self.root.destroy()
            return
        self.root.after(50, self.poll)

    def close(self):
        self.closing = True
        self.stop_record()
        if self.worker is not None:
            self.disconnect()
        else:
            self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description='Power Deck 坐标监测窗口')
    parser.add_argument('--board', default='192.168.1.105')
    parser.add_argument('--port', type=int, default=5005)
    parser.add_argument('--discovery-port', type=int, default=5006)
    parser.add_argument('--demo', action='store_true', help='明确标注的本地演示，不连接板卡')
    args = parser.parse_args()
    root = tk.Tk()
    Dashboard(root, args.board, args.port, args.discovery_port, args.demo)
    root.mainloop()


if __name__ == '__main__':
    main()
