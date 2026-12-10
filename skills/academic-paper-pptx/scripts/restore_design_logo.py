#!/usr/bin/env python3
"""Restore the exact authorized logo to a mapped converter picture.
Only for approved new default decks. No global theme or shared image mutation.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import posixpath
import tempfile
import zipfile
from io import BytesIO
from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from PIL import Image
from qa_design import SLOTS,CANVAS
from replace_equation import fingerprint

REL="http://schemas.openxmlformats.org/package/2006/relationships"
CT="http://schemas.openxmlformats.org/package/2006/content-types"
IMAGE_REL="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"

def geometry(iw,ih):
    x,y,w,h=(v*CANVAS["emu_per_px"] for v in SLOTS["logo"])
    scale=min(Fraction(w,iw),Fraction(h,ih))
    pw,ph=round(iw*scale),round(ih*scale)
    return x+(w-pw)//2,y+(h-ph)//2,pw,ph

def xml(root):
    return etree.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True)

def restore(source,output,slide,name,expected_sha,asset,asset_sha):
    source,output=Path(source).resolve(strict=True),Path(output).resolve()
    if source==output or output.exists():raise FileExistsError("Use separate new output")
    blob=Path(asset).read_bytes()
    if sha256(blob).hexdigest()!=asset_sha:raise ValueError("Approved logo hash mismatch")
    with Image.open(BytesIO(blob)) as im:
        if im.format not in ("PNG","JPEG"):raise ValueError("Use original authorized PNG or JPEG")
        if im.getexif().get(274,1)!=1:raise ValueError("Normalize authorized image orientation before approval")
        size=im.size
    # EXIF access may consume the stream; verify on a freshly opened image.
    with Image.open(BytesIO(blob)) as im:
        im.verify()
    p=Presentation(str(source))
    if (p.slide_width,p.slide_height)!=(CANVAS["width_emu"],CANVAS["height_emu"]):raise ValueError("Wrong canvas")
    if not 1<=slide<=len(p.slides):raise ValueError("Invalid slide")
    page=p.slides[slide-1];matches=[s for s in page.shapes if s.name==name]
    if len(matches)!=1:raise ValueError("Ambiguous mapped logo")
    sh=matches[0]
    if sh.shape_type!=MSO_SHAPE_TYPE.PICTURE or fingerprint(sh)!=expected_sha or sh.rotation:raise ValueError("Stale or unsupported mapped logo")
    if page._element.xpath("./p:timing"):raise ValueError("Animated slide requires separate audit")
    x,y,w,h=(v*CANVAS["emu_per_px"] for v in SLOTS["logo"])
    if not(sh.left<x+w and sh.left+sh.width>x and sh.top<y+h and sh.top+sh.height>y):
        raise ValueError("Mapped picture is outside approved logo slot")
    before={s.shape_id:fingerprint(s) for s in page.shapes}
    # Mature python-pptx OPC image registration, NOT shared-part byte replacement.
    # Only the mapped picture is rebound; unrelated references to its old
    # screenshot remain intact. Package edits are scoped to this slide/rels.
    image,rid=page.part.get_or_add_image_part(BytesIO(blob))
    media=str(image.partname).lstrip("/")
    if image.blob!=blob:raise ValueError("Original bytes not retained")
    blips=sh._element.xpath("./p:blipFill/a:blip")
    if len(blips)!=1 or blips[0].get(qn("r:link")):raise ValueError("Unsupported picture link")
    blips[0].set(qn("r:embed"),rid)
    sh.crop_left=sh.crop_right=sh.crop_top=sh.crop_bottom=0
    sh.left,sh.top,sh.width,sh.height=geometry(*size)
    sid=sh.shape_id
    part=str(page.part.partname).lstrip("/")
    relpart=posixpath.join(posixpath.dirname(part),"_rels",posixpath.basename(part)+".rels")
    patch={part:xml(page._element)}
    added={}
    with tempfile.TemporaryDirectory() as td:
        candidate=Path(td)/"verified.pptx"
        with zipfile.ZipFile(source) as a:
            names=a.namelist()
            if len(names)!=len(set(names)) or a.testzip() or any(n.startswith("_xmlsignatures/") for n in names):raise ValueError("Invalid or signed package")
            rels=etree.fromstring(a.read(relpart))
            target=posixpath.relpath(media,posixpath.dirname(part))
            old=[r for r in rels if r.get("Id")==rid]
            if old:
                if len(old)!=1 or old[0].get("Type")!=IMAGE_REL or old[0].get("TargetMode")=="External" or posixpath.normpath(posixpath.join(posixpath.dirname(part),old[0].get("Target","")))!=media:
                    raise ValueError("Image relationship collision")
            else:
                etree.SubElement(rels,"{%s}Relationship"%REL,Id=rid,Type=IMAGE_REL,Target=target)
                patch[relpart]=xml(rels)
            if media in names:
                if a.read(media)!=blob:raise ValueError("Media part collision")
            else:
                added[media]=blob
                types=etree.fromstring(a.read("[Content_Types].xml"))
                ext=posixpath.splitext(media)[1][1:].lower()
                defaults=[n.get("ContentType") for n in types if n.tag=="{%s}Default"%CT and n.get("Extension","").lower()==ext]
                overrides=[n.get("ContentType") for n in types if n.tag=="{%s}Override"%CT and n.get("PartName")=="/"+media]
                if overrides and overrides!=[image.content_type]:raise ValueError("Content type collision")
                if not overrides and defaults!=[image.content_type]:
                    etree.SubElement(types,"{%s}Override"%CT,PartName="/"+media,ContentType=image.content_type)
                    patch["[Content_Types].xml"]=xml(types)
            with zipfile.ZipFile(candidate,"w") as b:
                for member in a.infolist():b.writestr(member,patch.get(member.filename,a.read(member.filename)))
                for n,data in added.items():b.writestr(n,data,compress_type=zipfile.ZIP_DEFLATED)
        new=Presentation(str(candidate));ns=new.slides[slide-1].shapes
        if [s.shape_id for s in ns]!=list(before):raise ValueError("Shape identity/order changed")
        logo=next(s for s in ns if s.shape_id==sid)
        if logo.name!=name or logo.image.blob!=blob or (logo.left,logo.top,logo.width,logo.height)!=geometry(*size) or any((logo.crop_left,logo.crop_right,logo.crop_top,logo.crop_bottom)):raise ValueError("Logo restoration mismatch")
        if any(fingerprint(s)!=before[s.shape_id] for s in ns if s.shape_id!=sid):raise ValueError("Unrelated shape changed")
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(candidate) as b:
            if b.testzip() or set(b.namelist())!=set(a.namelist())|set(added) or any(a.read(n)!=b.read(n) for n in a.namelist() if n not in patch):raise ValueError("Unexpected package changes")
        with output.open("xb") as f:f.write(candidate.read_bytes())
    return {"status":"PASS_LOGO_STRUCTURE_ONLY","slide":slide,"name":name,"asset_sha256":asset_sha,"geometry_emu":list(geometry(*size)),"changed_parts":list(patch),"added_parts":list(added),"writer":"python-pptx OPC registration and guarded source package patch"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input");p.add_argument("output");p.add_argument("--slide",type=int,required=True);p.add_argument("--name",required=True);p.add_argument("--expected-sha256",required=True);p.add_argument("--asset",required=True);p.add_argument("--asset-sha256",required=True);p.add_argument("--authorized-new-deck",action="store_true",required=True)
    a=p.parse_args();print(json.dumps(restore(a.input,a.output,a.slide,a.name,a.expected_sha256,a.asset,a.asset_sha256),ensure_ascii=False,indent=2))
