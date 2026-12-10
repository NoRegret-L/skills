#!/usr/bin/env python3
"""Verify actual rendered contribution of native equations using a negative control."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile
from lxml import etree
from pptx import Presentation
from PIL import Image,ImageChops
import fitz

P='http://schemas.openxmlformats.org/presentationml/2006/main'
M='http://schemas.openxmlformats.org/officeDocument/2006/math'

def render_pdf(deck,out,renderer='libreoffice'):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([renderer,'-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(out),str(Path(deck).resolve())],check=True,timeout=180)
    pdf=out/(Path(deck).stem+'.pdf')
    if not pdf.is_file():raise RuntimeError('No actual PDF')
    return pdf

def check_rendered_math(deck,pdf,equations,renderer='libreoffice'):
    deck,pdf=Path(deck).resolve(),Path(pdf).resolve();p=Presentation(deck)
    issues=[];results=[];roots={};regions=[];seen=set()
    with tempfile.TemporaryDirectory() as td,fitz.open(pdf) as original:
        work=Path(td)
        if len(original)!=len(p.slides):raise ValueError('Slide/PDF count mismatch')
        for e in equations:
            slide=e['slide'];name=e['id']
            if not 1<=slide<=len(p.slides) or (slide,name) in seen:raise ValueError('Invalid or duplicate formula mapping')
            seen.add((slide,name));page=p.slides[slide-1];targets=[s for s in page.shapes if s.name==name]
            if len(targets)!=1:raise ValueError('Ambiguous formula '+name)
            shape=targets[0];member=str(page.part.partname).lstrip('/')
            root=roots.setdefault(member,deepcopy(page._element));matches=[]
            for sh in root.iter('{%s}sp'%P):
                c=sh.find('./{%s}nvSpPr/{%s}cNvPr'%(P,P))
                if c is not None and c.get('name')==name:matches.append(sh)
            if len(matches)!=1 or len(list(matches[0].iter('{%s}oMath'%M)))!=1:raise ValueError('Native formula missing '+name)
            matches[0].getparent().remove(matches[0]);op=original[slide-1]
            rect=fitz.Rect(shape.left/p.slide_width*op.rect.width,shape.top/p.slide_height*op.rect.height,(shape.left+shape.width)/p.slide_width*op.rect.width,(shape.top+shape.height)/p.slide_height*op.rect.height)
            if rect.is_empty or not op.rect.contains(rect):raise ValueError('Invalid formula geometry '+name)
            if any(s==slide and rect.intersects(r) for s,_,r in regions):raise ValueError('Overlapping formula bounds require independent review')
            regions.append((slide,name,rect))
        if not regions:raise ValueError('No expected native equations')
        # One negative-control render for all disjoint equation regions.
        # Other package parts are unchanged; the original remains untouched.
        negative=work/'negative.pptx'
        with zipfile.ZipFile(deck) as z,zipfile.ZipFile(negative,'w') as w:
            for info in z.infolist():w.writestr(info,etree.tostring(roots[info.filename],encoding='UTF-8',xml_declaration=True,standalone=True) if info.filename in roots else z.read(info.filename))
        neg_pdf=render_pdf(negative,work,renderer)
        with fitz.open(neg_pdf) as control:
            if len(control)!=len(original):raise ValueError('Negative control page count changed')
            for slide,name,rect in regions:
                op,np=original[slide-1],control[slide-1]
                if op.rect!=np.rect:raise ValueError('Negative control page geometry changed')
                a=op.get_pixmap(matrix=fitz.Matrix(2,2),clip=rect,alpha=False);b=np.get_pixmap(matrix=fitz.Matrix(2,2),clip=rect,alpha=False)
                if (a.width,a.height)!=(b.width,b.height) or min(a.width,a.height)<=0:raise ValueError('Invalid render bounds')
                diff=ImageChops.difference(Image.frombytes('RGB',(a.width,a.height),a.samples),Image.frombytes('RGB',(b.width,b.height),b.samples))
                visible=diff.getbbox() is not None
                results.append({'id':name,'slide':slide,'visible':visible,'changed_bounds':diff.getbbox()})
                if not visible:issues.append('Formula has no rendered contribution: '+name)
    return {'status':'FAIL' if issues else 'PASS_VISIBILITY_ONLY','equations':results,'issues':issues,'renderer':subprocess.check_output([renderer,'--version'],text=True).strip()}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx');p.add_argument('pdf');p.add_argument('--manifest',required=True);p.add_argument('--renderer',default='libreoffice');a=p.parse_args();r=check_rendered_math(a.pptx,a.pdf,json.loads(Path(a.manifest).read_text())['equations'],a.renderer);print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(2 if r['issues'] else 0)
