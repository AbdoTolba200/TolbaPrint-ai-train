"""Stdlib-only tests for caps.py and the caps line. Run from scripts/: python test_caps.py"""
import json,os,sys
D=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,D)
os.environ["TOLBA_CAPS"]="1"
import caps as C,common
cur=dict(paperSize="LEGAL",colorMode="COLOR",duplexMode="DUPLEX_LONG",quality="HIGH",paperSource="TRAY2",copies=3)
assert C.line(C.full())=="full"
mono=C.full();mono["color"]=False;assert C.line(mono)=="colorMode=MONO"
g,ch=C.narrow(cur,mono,cur);assert g["colorMode"]=="MONO" and ch==["colorMode"]            # mono printer + color request -> MONO
a4=dict(C.full(),sizes=["A4"],duplex=False,qualities=["DRAFT"],sources=["AUTO"]);assert C.line(a4)=="paperSize=A4 duplexMode=SIMPLEX quality=DRAFT paperSource=AUTO"
g,ch=C.narrow(cur,a4,cur);assert (g["paperSize"],g["duplexMode"],g["quality"],g["paperSource"],g["copies"])==("A4","SIMPLEX","DRAFT","AUTO",3) and not C.violations(g,a4)
assert C.parse_line(C.line(a4))==a4 and C.closest_size("LEGAL",["A5","A4"])=="A4" and C.closest_quality("HIGH",["DRAFT","NORMAL"])=="NORMAL"
assert C.narrow(dict(cur,colorMode="AUTO"),mono,cur)[0]["colorMode"]=="MONO"                 # AUTO is not safe on a mono device
assert C.violations(dict(cur),mono)==["color"] and C.violations(dict(cur,paperSize="A3"),C.full())==["size"]
assert "MONO" in C.gbnf(mono) and "COLOR" not in C.gbnf(mono) and "COLOR" not in C.gbnf(mono,True)
p=common.prompt("x",cur,C.line(mono));assert "\ncaps: colorMode=MONO\nrequest: x" in p
assert "caps:" not in __import__("subprocess").run([sys.executable,"-c","import common;print(common.prompt('x',dict(paperSize='A4',colorMode='COLOR',duplexMode='SIMPLEX',quality='NORMAL',paperSource='AUTO',copies=1)))"],cwd=D,capture_output=True,text=True,env={k:v for k,v in os.environ.items() if k!="TOLBA_CAPS"}).stdout   # default: no caps line
print("caps OK")
