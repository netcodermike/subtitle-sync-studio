"""SRT timing editor. Originals are only replaced when explicitly selected on export."""
import re,sys,unittest
from pathlib import Path
def millis(text):
    h,m,s,ms=map(int,re.split('[:,]',text))
    if m>=60 or s>=60:
        raise ValueError('SRT minutes and seconds must be below 60')
    return ((h*60+m)*60+s)*1000+ms
def stamp(value):
    value=max(0,value);s,ms=divmod(value,1000);m,s=divmod(s,60);h,m=divmod(m,60);return f'{h:02}:{m:02}:{s:02},{ms:03}'
def parse(text):
    rows=[]
    text=text.removeprefix('\ufeff').replace('\r\n','\n').replace('\r','\n')
    lines=text.strip('\n').split('\n')
    start=next((i for i,line in enumerate(lines) if line.strip()),len(lines))
    stop=next((len(lines)-i for i,line in enumerate(reversed(lines)) if line.strip()),start)
    for block in re.split(r'\n(?:[ \t]*\n)+','\n'.join(lines[start:stop])):
        lines=block.splitlines()
        if len(lines)<3 or not re.fullmatch(r'\d+',lines[0]):raise ValueError('Expected numbered SRT blocks')
        m=re.fullmatch(r'(\d{2,}:\d{2}:\d{2},\d{3})[ \t]+-->[ \t]+(\d{2,}:\d{2}:\d{2},\d{3})',lines[1])
        if not m:raise ValueError('Invalid SRT timestamp line')
        a,b=map(millis,m.groups())
        if b<a:raise ValueError('Cue ends before it begins')
        rows.append((a,b,'\n'.join(lines[2:])))
    return rows
def render(rows,offset,drop_elapsed=False):
    included=((a,b,text) for a,b,text in rows if not drop_elapsed or b+offset>0)
    blocks=[f'{i}\n{stamp(a+offset)} --> {stamp(b+offset)}\n{text}' for i,(a,b,text) in enumerate(included,1)]
    return '\n\n'.join(blocks)+'\n' if blocks else ''
class Tests(unittest.TestCase):
    def test_roundtrip(self):
        rows=parse('1\n00:00:01,100 --> 00:00:02,200\nHello\nworld\n');self.assertEqual(parse(render(rows,500))[0],(1600,2700,'Hello\nworld'));self.assertEqual(parse(render(rows,-2000))[0][:2],(0,200))
    def test_invalid(self):
        with self.assertRaises(ValueError):parse('bad')
        for timestamp in ('00:60:00,000','00:00:60,000'):
            with self.assertRaisesRegex(ValueError,'below 60'):
                parse(f'1\n{timestamp} --> 01:01:01,000\ntext')
        self.assertEqual(stamp(3600123),'01:00:00,123')
    def test_drop_elapsed_and_keep_cue_whitespace(self):
        rows=parse('\ufeff1\r00:00:00,000 --> 00:00:01,000\rFirst\r \r2\r00:00:01,000 --> 00:00:02,000\r  Remain  \r')
        self.assertEqual(rows[-1][-1],'  Remain  ')
        self.assertEqual(len(parse(render(rows,-1000))),2)
        self.assertEqual(parse(render(rows,-1000,True)),[(0,1000,'  Remain  ')])
        self.assertEqual(render(rows,-2000,True),'')
def ui():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk();root.title('Subtitle Sync Studio');root.geometry('900x640');rows=[]
    panel=ttk.Frame(root,padding=18);panel.pack(fill='both',expand=True);ttk.Label(panel,text='Move the words into time.',font=('Segoe UI',24)).pack(anchor='w')
    offset=tk.StringVar(value='0');ttk.Label(panel,text='Global offset in milliseconds (negative = earlier)').pack(anchor='w');ttk.Entry(panel,textvariable=offset).pack(fill='x')
    drop_elapsed=tk.BooleanVar()
    preview=tk.Text(panel,wrap='word',state='disabled')
    def draw(*args):
        try:result=render(rows,int(offset.get()),drop_elapsed.get())
        except ValueError:result='Enter a whole-number offset in milliseconds.'
        preview.configure(state='normal')
        preview.delete('1.0','end');preview.insert('1.0',result)
        preview.configure(state='disabled')
    ttk.Checkbutton(panel,text='Omit cues that end at or before zero',variable=drop_elapsed,command=draw).pack(anchor='w',pady=(8,0))
    preview.pack(fill='both',expand=True,pady=12)
    def load():
        nonlocal rows
        path=filedialog.askopenfilename(filetypes=[('SRT','*.srt')])
        if path:
            try:rows=parse(Path(path).read_text(encoding='utf-8-sig'));offset.set('0');draw()
            except (OSError,ValueError)as e:messagebox.showerror('Open failed',str(e))
    def save():
        if not rows:return
        try:
            value=int(offset.get());path=filedialog.asksaveasfilename(defaultextension='.srt')
            if path:Path(path).write_text(render(rows,value,drop_elapsed.get()),encoding='utf-8')
        except (OSError,ValueError)as e:messagebox.showerror('Export failed',str(e))
    ttk.Button(panel,text='Open SRT',command=load).pack(side='left');ttk.Button(panel,text='Export shifted SRT',command=save).pack(side='left');offset.trace_add('write',draw);root.mainloop()
if __name__=='__main__':unittest.main(argv=[sys.argv[0]])if '--self-test'in sys.argv else ui()
