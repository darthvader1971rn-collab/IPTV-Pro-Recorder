import tkinter as tk
from tkinter import messagebox, filedialog, ttk
import subprocess, os, time, requests, re, gzip
from datetime import datetime, timedelta
import xml.etree.ElementTree as ET
import threading

class IPTVMasterRecorder:
    def __init__(self, root):
        self.root = root
        self.root.title("IPTV Pro - Global Queue Stable Edition")
        self.root.geometry("1100x950")
        self.root.configure(bg="#121212")
        
        self.epg_sources = {"OtoPay": "https://iptv.otopay.io/guide.xml", "OVH": "https://epg.ovh/plar.gz"}
        self.epg_folder = os.path.join(os.getcwd(), "EPG")
        self.default_save_path = os.path.join(os.getcwd(), "Nagrania")
        
        self.recording_queue = []
        self.is_running = False
        
        for folder in [self.epg_folder, self.default_save_path]:
            os.makedirs(folder, exist_ok=True)
        
        self.setup_ui()

    def setup_ui(self):
        style = {"bg": "#121212", "fg": "#ffffff", "font": ("Segoe UI", 10)}
        header = tk.Frame(self.root, bg="#121212"); header.pack(fill="x", padx=20, pady=10)
        tk.Label(header, text="Źródło EPG:", **style).pack(side="left")
        self.epg_src_var = tk.StringVar(value="OtoPay")
        ttk.Combobox(header, textvariable=self.epg_src_var, values=list(self.epg_sources.keys()), width=10, state="readonly").pack(side="left", padx=5)
        tk.Button(header, text="AKTUALIZUJ EPG", command=self.auto_load_epg, bg="#2980b9", fg="white").pack(side="left")

        m3u_f = tk.Frame(self.root, bg="#1e1e1e", padx=10, pady=10); m3u_f.pack(fill="x", padx=20)
        tk.Button(m3u_f, text="1. ZAŁADUJ LISTĘ M3U", command=self.import_m3u, bg="#2c3e50", fg="white").pack(fill="x")
        self.chan_var = tk.StringVar()
        self.chan_combo = ttk.Combobox(m3u_f, textvariable=self.chan_var, width=80, state="readonly"); self.chan_combo.pack(pady=5)

        opt_f = tk.Frame(m3u_f, bg="#1e1e1e"); opt_f.pack(fill="x", pady=5)
        self.rec_mode_var = tk.StringVar(value="Pełne (Audio + Napisy + Mapowanie)")
        ttk.Combobox(opt_f, textvariable=self.rec_mode_var, values=["Tylko Video + Audio (Standard)", "Pełne (Audio + Napisy + Mapowanie)"], state="readonly", width=35).pack(side="left", padx=10)
        self.fmt_var = tk.StringVar(value=".mkv"); ttk.Combobox(opt_f, textvariable=self.fmt_var, values=[".mkv", ".mp4"], width=7, state="readonly").pack(side="left", padx=5)

        self.btn_show_epg = tk.Button(self.root, text="2. OTWÓRZ EPG I DODAJ DO KOLEJKI", command=self.open_epg_browser, bg="#d35400", fg="white", state="disabled", height=2)
        self.btn_show_epg.pack(fill="x", padx=20, pady=10)

        path_frame = tk.Frame(self.root, bg="#1e1e1e", padx=10, pady=5); path_frame.pack(fill="x", padx=20, pady=5)
        self.lbl_path = tk.Label(path_frame, text=f"Domyślny zapis: {self.default_save_path}", bg="#1e1e1e", fg="#aaa", font=("Segoe UI", 9)); self.lbl_path.pack(side="left")
        tk.Button(path_frame, text="ZMIEŃ DOMYŚLNY FOLDER", command=self.choose_default_folder, bg="#7f8c8d", fg="white", font=("Segoe UI", 8)).pack(side="right")

        ctrl = tk.Frame(self.root, bg="#222", pady=10); ctrl.pack(fill="x", padx=20)
        self.lbl_q = tk.Label(ctrl, text="Zadania w kolejce: 0", bg="#222", fg="#ffcc00", font=("Segoe UI", 11, "bold")); self.lbl_q.pack(side="left", padx=20)
        tk.Button(ctrl, text="START NAGRYWANIA", command=self.start_global_queue, bg="#27ae60", fg="white", font=("Segoe UI", 11, "bold"), width=25).pack(side="right", padx=20)
        tk.Button(ctrl, text="WYCZYŚĆ KOLEJKĘ", command=self.clear_queue, bg="#c0392b", fg="white").pack(side="right")

        self.log_box = tk.Text(self.root, height=20, bg="#000", fg="#00ff00", font=("Consolas", 9)); self.log_box.pack(fill="both", padx=20, pady=10)

    def log(self, msg): self.log_box.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n"); self.log_box.see(tk.END); self.root.update()
    def choose_default_folder(self): f = filedialog.askdirectory(); (self.lbl_path.config(text=f"Domyślny zapis: {f}"), setattr(self, 'default_save_path', f)) if f else None
    def clear_queue(self): self.recording_queue = []; self.lbl_q.config(text="Zadania w kolejce: 0"); self.log("Kolejka wyczyszczona.")

    def auto_load_epg(self):
        url = self.epg_sources[self.epg_src_var.get()]
        self.epg_path = os.path.join(self.epg_folder, f"guide_{self.epg_src_var.get()}{'.xml' if 'xml' in url else '.gz'}")
        self.log(f"Pobieranie EPG..."); r = requests.get(url, stream=True)
        with open(self.epg_path, 'wb') as f: [f.write(chunk) for chunk in r.iter_content(8192)]
        self.log("Baza EPG gotowa.")

    def import_m3u(self):
        f_p = filedialog.askopenfilename(filetypes=[("M3U", "*.m3u")])
        if not f_p: return
        with open(f_p, "r", encoding="utf-8") as f:
            matches = re.findall(r'#EXTINF:.*tvg-name="([^"]+)".*?,\s*(.*?)\n(http[^\s]+)', f.read())
            self.channels_dict = {m[0]: {"url": m[2].strip()} for m in matches}
        self.chan_combo['values'] = sorted(list(self.channels_dict.keys())); self.btn_show_epg.config(state="normal"); self.log(f"Wczytano {len(self.channels_dict)} kanałów.")

    def open_epg_browser(self):
        chan_m3u, rec_mode, file_fmt = self.chan_var.get(), self.rec_mode_var.get(), self.fmt_var.get()
        win = tk.Toplevel(self.root); win.geometry("950x750"); win.title(f"EPG: {chan_m3u}")
        day_label = "Ostatnie 96h (Domyślnie)"
        day_var = tk.StringVar(value=day_label)
        ttk.Combobox(win, textvariable=day_var, values=[day_label] + [(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(11)], state="readonly", width=25).pack(pady=10)
        tree = ttk.Treeview(win, columns=("S", "E", "T"), show="headings", selectmode="extended"); tree.pack(fill="both", expand=True)
        tree.heading("S", text="Start"); tree.heading("E", text="Koniec"); tree.heading("T", text="Tytuł")
        p_file = gzip.open(self.epg_path, 'rb') if self.epg_path.endswith(".gz") else open(self.epg_path, 'rb')
        root_xml = ET.parse(p_file).getroot()
        target_id = next((c.get('id') for c in root_xml.findall('channel') if c.get('id').lower() == chan_m3u.lower() or c.findtext('display-name','').lower() == chan_m3u.lower()), None)
        def refresh(*args):
            tree.delete(*tree.get_children())
            now = datetime.now(); progs = []
            for p in root_xml.findall(f"programme[@channel='{target_id}']"):
                s, e = datetime.strptime(p.get('start')[:14], "%Y%m%d%H%M%S"), datetime.strptime(p.get('stop')[:14], "%Y%m%d%H%M%S")
                if s > (now + timedelta(hours=12)): continue
                if day_var.get() == day_label:
                    if s > (now - timedelta(hours=96)): progs.append((s, e, p.findtext('title'), p.findtext('desc', "")))
                elif s.strftime("%Y-%m-%d") == day_var.get(): progs.append((s, e, p.findtext('title'), p.findtext('desc', "")))
            for prog in sorted(progs, key=lambda x: x[0]): tree.insert("", "end", values=(prog[0].strftime("%Y-%m-%d %H:%M"), prog[1].strftime("%H:%M"), prog[2]), tags=(prog[3],))
        day_var.trace('w', refresh); refresh()
        
        def open_multi_editor():
            selected = tree.selection()
            if not selected: return
            ed_win = tk.Toplevel(win); ed_win.title("Edytor Kolejki"); ed_win.geometry("1100x600"); ed_win.configure(bg="#222")
            canvas = tk.Canvas(ed_win, bg="#222"); scrollbar = ttk.Scrollbar(ed_win, orient="vertical", command=canvas.yview)
            scroll_frame = tk.Frame(canvas, bg="#222"); scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=scroll_frame, anchor="nw"); canvas.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
            entries = []
            for item in selected:
                v, desc = tree.item(item)['values'], tree.item(item)['tags'][0]
                s_b = datetime.strptime(v[0], "%Y-%m-%d %H:%M")
                e_h, e_m = map(int, v[1].split(":")); e_b = s_b.replace(hour=e_h, minute=e_m)
                if e_b <= s_b: e_b += timedelta(days=1)
                res = re.findall(r'[sS]\d+[eE]\d+|\d+x\d+|[Oo]dcinek\s*\d+', v[2] + " " + desc)
                clean_n = "".join([c if c.isalnum() or c in (" ", "-", ")", "(") else "" for c in f"{v[2]} {' '.join(res)}"]).strip()
                row = tk.Frame(scroll_frame, bg="#333", pady=5); row.pack(fill="x", padx=10, pady=2)
                e_n = tk.Entry(row, width=40); e_n.insert(0, clean_n); e_n.grid(row=0, column=0, padx=5)
                e_s = tk.Entry(row, width=16); e_s.insert(0, (s_b - timedelta(minutes=4)).strftime("%Y-%m-%d %H:%M")); e_s.grid(row=0, column=1)
                e_e = tk.Entry(row, width=16); e_e.insert(0, (e_b + timedelta(minutes=6)).strftime("%Y-%m-%d %H:%M")); e_e.grid(row=0, column=2)
                p_v = tk.StringVar(value=self.default_save_path); tk.Entry(row, textvariable=p_v, width=20, state="readonly").grid(row=0, column=3)
                tk.Button(row, text="Folder", command=lambda v=p_v: [v.set(f) for f in [filedialog.askdirectory()] if f]).grid(row=0, column=4)
                entries.append({"name": e_n, "start": e_s, "end": e_e, "path": p_v})
            def confirm():
                for e in entries:
                    try:
                        self.recording_queue.append({"url": self.channels_dict[chan_m3u]['url'], "start": datetime.strptime(e['start'].get(), "%Y-%m-%d %H:%M"), "end": datetime.strptime(e['end'].get(), "%Y-%m-%d %H:%M"), "filename": e['name'].get().strip(), "save_dir": e['path'].get(), "mode": rec_mode, "fmt": file_fmt})
                    except: pass
                self.lbl_q.config(text=f"Zadania w kolejce: {len(self.recording_queue)}"); ed_win.destroy(); win.destroy(); self.log(f"Dodano audycje z {chan_m3u}.")
            tk.Button(ed_win, text="ZATWIERDŹ DO KOLEJKI GŁÓWNEJ", bg="#27ae60", fg="white", height=2, command=confirm).pack(fill="x", side="bottom")
        tk.Button(win, text="EDYTUJ I ZATWIERDŹ ZAZNACZONE", command=open_multi_editor, bg="#27ae60", fg="white", height=2).pack(fill="x")

    def start_global_queue(self):
        if not self.recording_queue: return
        if not self.is_running: threading.Thread(target=self.process_queue, daemon=True).start()

    def process_queue(self):
        self.is_running = True
        ffmpeg_exe = os.path.join(os.getcwd(), "ffmpeg.exe") if os.path.exists("ffmpeg.exe") else 'ffmpeg'
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

        while self.recording_queue:
            task = self.recording_queue.pop(0); self.lbl_q.config(text=f"Zadania w kolejce: {len(self.recording_queue)}")
            current = task['start']
            while current < task['end']:
                dur = min(3600, int((task['end'] - current).total_seconds()))
                out_name = f"{task['filename']} {current.strftime('%H-%M')}{task['fmt']}"
                out_path = os.path.join(task['save_dir'], out_name)
                
                def attempt(m):
                    f_args = ['-map', '0', '-c', 'copy'] if "Pełne" in m else ['-c', 'copy', '-sn']
                    cmd = [ffmpeg_exe, '-y', '-user_agent', ua, '-reconnect', '1', '-i', f"{task['url']}?utc={int(current.timestamp())}", '-t', str(dur)] + f_args + [out_path]
                    self.log(f"Start: {out_name} ({m})")
                    proc = subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE)
                    time.sleep(60) # Strażnik 60s
                    if proc.poll() is None:
                        if not os.path.exists(out_path) or os.path.getsize(out_path) < 1024:
                            self.log("Błąd przyrostu. Ratowanie..."); proc.terminate(); return False
                    proc.wait(); return os.path.exists(out_path) and os.path.getsize(out_path) > 1024
                
                if not attempt(task['mode']) and "Pełne" in task['mode']:
                    self.log("FALLBACK: Tryb Standardowy..."); attempt("Tylko Video + Audio (Standard)")
                current += timedelta(seconds=3600)
            time.sleep(10)
        self.is_running = False; self.log("KOLEJKA ZAKOŃCZONA.")

if __name__ == "__main__":
    root = tk.Tk(); app = IPTVMasterRecorder(root); root.mainloop()