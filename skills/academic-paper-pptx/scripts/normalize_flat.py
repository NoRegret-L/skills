#!/usr/bin/env python3
"""Normalize only an explicitly authorized new deck's default flat theme."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
from lxml import etree
from pptx import Presentation

A='http://schemas.openxmlformats.org/drawingml/2006/main'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
def q(ns,tag):return f'{{{ns}}}{tag}'
SHADOW={q(A,k) for k in ('outerShdw','innerShdw','prstShdw')}
SHAPE_PROPS={q(P,'spPr'),q(P,'grpSpPr'),q(A,'spPr')}
EFFECTS={q(A,'effectLst'),q(A,'effectDag')}
TAIL={q(A,k) for k in ('scene3d','sp3d','extLst')}

def normalize(source,output):
    source,output=Path(source).resolve(strict=True),Path(output).resolve()
    if source==output or output.exists():raise FileExistsError('Use a new output')
    deck=Presentation(str(source))
    slide_parts={str(s.part.partname).lstrip('/') for s in deck.slides}
    changes=[]
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)/'normalized.pptx'
        with zipfile.ZipFile(source) as z,zipfile.ZipFile(tmp,'w') as w:
            if len(z.namelist())!=len(set(z.namelist())) or z.testzip() or any(n.startswith('_xmlsignatures/') for n in z.namelist()):
                raise ValueError('Invalid or signed package')
            for member in z.infolist():
                name=member.filename;data=z.read(name)
                if not(name.startswith('ppt/') and name.endswith('.xml')):
                    w.writestr(member,data);continue
                root=etree.fromstring(data);changed=False
                if any(n.get('name','').lower()=='gray-body-panel' for n in root.iter(q(P,'cNvPr'))):
                    raise ValueError('Gray body panel requires source correction: '+name)
                for n in list(root.iter()):
                    if n.tag in SHADOW:
                        n.getparent().remove(n);changed=True
                    elif n.tag==q(A,'effectRef') and n.get('idx')!='0':
                        n.set('idx','0');changed=True
                if name.startswith(('ppt/slides/','ppt/slideMasters/','ppt/slideLayouts/')):
                    for n in root.iter():
                        if n.tag in SHAPE_PROPS and not any(c.tag in EFFECTS for c in n):
                            at=next((i for i,c in enumerate(n) if c.tag in TAIL),len(n))
                            n.insert(at,etree.Element(q(A,'effectLst')));changed=True
                if name in slide_parts:
                    c=root.find(q(P,'cSld'));bg=c.find(q(P,'bg'))
                    existing=bg.find('./'+q(P,'bgPr')+'/'+q(A,'solidFill')+'/'+q(A,'srgbClr')) if bg is not None else None
                    if existing is None or existing.get('val','').upper()!='FFFFFF':
                        if bg is None:bg=etree.Element(q(P,'bg'));c.insert(0,bg)
                        else:
                            for node in list(bg):bg.remove(node)
                        prop=etree.SubElement(bg,q(P,'bgPr'));fill=etree.SubElement(prop,q(A,'solidFill'));etree.SubElement(fill,q(A,'srgbClr'),val='FFFFFF');etree.SubElement(prop,q(A,'effectLst'));changed=True
                if changed:
                    data=etree.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True);changes.append(name)
                w.writestr(member,data)
        check=Presentation(str(tmp))
        if len(check.slides)!=len(deck.slides):raise ValueError('Slide count changed')
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(tmp) as b:
            if a.namelist()!=b.namelist() or b.testzip():raise ValueError('Package integrity failure')
            if any(a.read(n)!=b.read(n) for n in a.namelist() if n not in changes):raise ValueError('Unexpected package change')
        with output.open('xb') as dst,tmp.open('rb') as src:shutil.copyfileobj(src,dst)
    return {'output':str(output),'changed_parts':changes,'status':'FLAT_STYLE_NORMALIZED_REQUIRES_QA'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input');p.add_argument('output');p.add_argument('--authorized-new-default-theme',action='store_true',required=True);a=p.parse_args();print(json.dumps(normalize(a.input,a.output),indent=2))
