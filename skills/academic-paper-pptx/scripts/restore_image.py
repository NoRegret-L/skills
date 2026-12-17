#!/usr/bin/env python3
"""Generic, structure-only restoration of an authorized original image into a
mapped converter picture. No theme or shared image mutation.

Shared with restore_design_logo.restore: identical OPC image registration and
fail-closed package verification. The only difference is geometry policy:
target_geometry=None keeps the mapped picture geometry untouched (research
figures; aspect ratio must match), while a supplied geometry (logo slot)
re-centres the picture to that slot.
"""
import posixpath
import tempfile
import zipfile
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from qa_design import CANVAS, SLOTS
from replace_equation import fingerprint

REL="http://schemas.openxmlformats.org/package/2006/relationships"
CT="http://schemas.openxmlformats.org/package/2006/content-types"
IMAGE_REL="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"


def geometry(iw,ih):
    """Centre the image within the approved logo slot, preserving its aspect ratio."""
    x,y,w,h=(v*CANVAS["emu_per_px"] for v in SLOTS["logo"])
    scale=min(Fraction(w,iw),Fraction(h,ih))
    pw,ph=round(iw*scale),round(ih*scale)
    return x+(w-pw)//2,y+(h-ph)//2,pw,ph


def xml(root):
    return etree.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True)


def _aspect_ok(iw,ih,w,h):
    """One-CSS-px quantisation tolerance on either projected dimension.

    Using Fractions avoids binary-float drift; the tolerance is anchored to the
    same EMU-per-CSS-px constant used by the design canvas.
    """
    tol=CANVAS["emu_per_px"]
    return (abs(Fraction(h)-Fraction(w*ih,iw))<=tol and
            abs(Fraction(w)-Fraction(h*iw,ih))<=tol)


def restore_picture(source,output,slide,name,expected_sha,asset,asset_sha,target_geometry=None):
    source,output=Path(source).resolve(strict=True),Path(output).resolve()
    if source==output or output.exists():raise FileExistsError("Use separate new output")
    if target_geometry is not None:
        if len(target_geometry)!=4 or any(not isinstance(v,int) or v<=0 for v in target_geometry):
            raise ValueError("Invalid target geometry; expected four positive EMU integers")
        target_geometry=tuple(target_geometry)
    blob=Path(asset).read_bytes()
    if sha256(blob).hexdigest()!=asset_sha:raise ValueError("Approved image hash mismatch")
    with Image.open(BytesIO(blob)) as im:
        if im.format not in ("PNG","JPEG"):raise ValueError("Use original authorized PNG or JPEG")
        if im.getexif().get(274,1)!=1:raise ValueError("Normalize authorized image orientation before approval")
        size=im.size
    # EXIF access may consume the stream; verify on a freshly opened image.
    with Image.open(BytesIO(blob)) as im:
        im.verify()
    p=Presentation(str(source))
    page=p.slides[slide-1] if isinstance(slide,int) and 1<=slide<=len(p.slides) else None
    if page is None:raise ValueError("Invalid slide")
    matches=[s for s in page.shapes if s.name==name]
    if len(matches)!=1:raise ValueError("Ambiguous mapped picture")
    sh=matches[0]
    if sh.shape_type!=MSO_SHAPE_TYPE.PICTURE or fingerprint(sh)!=expected_sha or sh.rotation:raise ValueError("Stale or unsupported mapped picture")
    if any((sh.crop_left,sh.crop_right,sh.crop_top,sh.crop_bottom)):raise ValueError("Arbitrary crop is unsupported; expected zero crop")
    if page._element.xpath("./p:timing"):raise ValueError("Animated slide requires separate audit")
    orig_geometry=(sh.left,sh.top,sh.width,sh.height)
    if target_geometry is None:
        final_geometry=orig_geometry
        # A research figure must not be stretched by a geometry change.
        if not _aspect_ok(size[0],size[1],orig_geometry[2],orig_geometry[3]):
            raise ValueError("Image aspect ratio does not match target shape geometry")
    else:
        final_geometry=target_geometry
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
    sh.left,sh.top,sh.width,sh.height=final_geometry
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
        restored=next(s for s in ns if s.shape_id==sid)
        if restored.name!=name or restored.image.blob!=blob or (restored.left,restored.top,restored.width,restored.height)!=final_geometry or any((restored.crop_left,restored.crop_right,restored.crop_top,restored.crop_bottom)):raise ValueError("Image restoration mismatch")
        if any(fingerprint(s)!=before[s.shape_id] for s in ns if s.shape_id!=sid):raise ValueError("Unrelated shape changed")
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(candidate) as b:
            if b.testzip() or set(b.namelist())!=set(a.namelist())|set(added) or any(a.read(n)!=b.read(n) for n in a.namelist() if n not in patch):raise ValueError("Unexpected package changes")
        with output.open("xb") as f:f.write(candidate.read_bytes())
    return {"status":"PASS_IMAGE_RESTORE_STRUCTURE_ONLY","slide":slide,"name":name,"asset_sha256":asset_sha,"geometry_emu":list(final_geometry),"changed_parts":list(patch),"added_parts":list(added),"writer":"python-pptx OPC registration and guarded source package patch"}
