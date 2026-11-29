"""Tkinter desktop controller. Run with: python -m evnia_ambiglow"""
import json
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from .core import Mode, Rule, RulesEngine, migrate_config
from .runtime import AmbiglowRuntime
from .transport import EvniaWinUSBTransport

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('Evnia Ambiglow'); self.geometry('720x520'); self.config_path = Path.home()/'.evnia-ambiglow.json'; self.running=False
        self.rules=[]; self.runtime=AmbiglowRuntime(RulesEngine(self.rules), EvniaWinUSBTransport()); self._build(); self._load()
    def _build(self):
        ttk.Label(self, text='Philips Evnia 49M2C8900', font=('Segoe UI', 16, 'bold')).pack(anchor='w', padx=18, pady=14)
        form=ttk.Frame(self); form.pack(fill='x', padx=18)
        ttk.Label(form,text='Executable').grid(row=0,column=0,sticky='w'); self.exe=tk.StringVar(); ttk.Entry(form,textvariable=self.exe,width=35).grid(row=0,column=1,padx=8)
        ttk.Button(form,text='Pick .exe',command=self.pick).grid(row=0,column=2)
        ttk.Label(form,text='Window contains').grid(row=1,column=0,sticky='w',pady=8); self.window=tk.StringVar(); ttk.Entry(form,textvariable=self.window,width=35).grid(row=1,column=1,padx=8)
        ttk.Label(form,text='Mode').grid(row=2,column=0,sticky='w'); self.mode=tk.StringVar(value=Mode.AMBIENT.value); ttk.Combobox(form,textvariable=self.mode,values=[m.value for m in Mode],state='readonly').grid(row=2,column=1,sticky='w',padx=8)
        ttk.Button(form,text='Add profile',command=self.add).grid(row=2,column=2)
        self.list=tk.Listbox(self,height=12); self.list.pack(fill='both',expand=True,padx=18,pady=14)
        bar=ttk.Frame(self); bar.pack(fill='x',padx=18,pady=8); self.status=tk.StringVar(value='Ready — live capture: optional dxcam; numpy is optional.')
        ttk.Button(bar,text='Start',command=lambda:self.set_running(True)).pack(side='left'); ttk.Button(bar,text='Stop',command=lambda:self.set_running(False)).pack(side='left',padx=6); ttk.Button(bar,text='Test red',command=self.test).pack(side='left'); ttk.Label(bar,textvariable=self.status).pack(side='right')
    def pick(self):
        p=filedialog.askopenfilename(filetypes=[('Executable','*.exe')]);
        if p: self.exe.set(Path(p).name)
    def add(self):
        r=Rule(self.exe.get() or '*',self.window.get(),Mode(self.mode.get())); self.rules.append(r); self.list.insert('end',f'{r.executable}  [{r.mode.value}]  {r.window_contains}'); self._save()
    def test(self):
        if self.runtime.test_pattern((255, 0, 0)): self.status.set('Test red sent')
        else: self.status.set('Hardware unavailable')
    def set_running(self,v):
        if v:
            if self.runtime.start(): self.running=True; self.status.set('Running')
            else: self.running=False; self.status.set('Hardware unavailable')
        else:
            self.runtime.stop(); self.running=False; self.status.set('Stopped')
    def _load(self):
        try:
            raw=json.loads(self.config_path.read_text()); data=migrate_config(raw)
            for p in data['profiles']: self.rules.append(Rule(p.get('executable','*'),p.get('window_contains',''),Mode(p.get('mode','off'))))
        except (OSError,ValueError,TypeError): pass
    def _save(self):
        data={'version':2,'settings':{},'profiles':[{'executable':r.executable,'window_contains':r.window_contains,'mode':r.mode.value} for r in self.rules]}
        try: self.config_path.write_text(json.dumps(data,indent=2),encoding='utf-8')
        except OSError: self.status.set('Could not save settings')
def main(): App().mainloop()
if __name__=='__main__': main()
