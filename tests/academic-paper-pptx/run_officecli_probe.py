"""Exercise actual pinned OfficeCLI rather than the simulated fallback."""
from pathlib import Path
import sys
import tempfile
import json
import shutil
import subprocess
from pptx import Presentation
from pptx.util import Inches
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"skills/academic-paper-pptx/scripts"))
from edit_shape import edit
from replace_equation import info,replace
from replace_table import replace_table

def run():
    cli=shutil.which("officecli")
    if not cli:raise RuntimeError("OfficeCLI executable missing")
    version=subprocess.check_output([cli,"--version"],text=True).strip()
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);a,b,c,e=[d/(x+".pptx") for x in "abce"]
        im=d/"preview.png";Image.new("RGB",(480,160),"white").save(im)
        p=Presentation();s=p.slides.add_slide(p.slide_layouts[6])
        sh=s.shapes.add_textbox(Inches(1),Inches(1),Inches(4),Inches(1));sh.name="target";sh.text="Evidence"
        sh=s.shapes.add_picture(str(im),Inches(1),Inches(3),Inches(4),Inches(1));sh.name="math-preview"
        sh=s.shapes.add_picture(str(im),Inches(6),Inches(3),Inches(4),Inches(1));sh.name="table-preview"
        p.save(a)
        result=[]
        for operation in ("geometry","formula","table"):
            try:
                if operation=="geometry":
                    r=edit(a,b,1,"target",{"x":2})
                elif operation=="formula":
                    m=info(a,1,"math-preview")
                    r=replace(a,c,1,"math-preview",m["xml_sha256"],"eq-test",r"\frac{x}{\sqrt{y}}","fixture",24,"000000")
                else:
                    m=info(a,1,"table-preview")
                    r=replace_table(a,e,1,"table-preview",m["xml_sha256"],"tbl-test",[["A","B"],["1","2"]],14,"fixture")
                result.append({"operation":operation,"writer":r["writer"],"actual_cli":r["writer"]=="OfficeCLI"})
            except Exception as err:
                result.append({"operation":operation,"actual_cli":False,"error":str(err)})
        print(json.dumps({"version":version,"operations":result},ensure_ascii=False,indent=2))
        if not all(x["actual_cli"] for x in result):raise RuntimeError("At least one native OfficeCLI path did not pass")

if __name__=="__main__":run()
