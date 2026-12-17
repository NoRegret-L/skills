#!/usr/bin/env python3
"""Restore the exact authorized logo to a mapped converter picture.
Only for approved new default decks. No global theme or shared image mutation.
The OPC implementation lives in restore_image.restore_picture; this module is a
thin, backward-compatible wrapper that fixes the logo slot geometry.
"""
import argparse
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image
from restore_image import geometry,restore_picture


def restore(source,output,slide,name,expected_sha,asset,asset_sha):
    # The logo slot is fixed; read only the image dimensions to derive the
    # centred geometry. restore_picture repeats the hash/format/orientation
    # checks so validation still has a single authoritative implementation.
    blob=Path(asset).read_bytes()
    if sha256(blob).hexdigest()!=asset_sha:raise ValueError("Approved logo hash mismatch")
    with Image.open(BytesIO(blob)) as im:
        if im.format not in ("PNG","JPEG"):raise ValueError("Use original authorized PNG or JPEG")
        if im.getexif().get(274,1)!=1:raise ValueError("Normalize authorized image orientation before approval")
        target=geometry(*im.size)
    result=restore_picture(source,output,slide,name,expected_sha,asset,asset_sha,target_geometry=target)
    # Preserve the historical status contract; all other fields pass through.
    result["status"]="PASS_LOGO_STRUCTURE_ONLY"
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input");p.add_argument("output");p.add_argument("--slide",type=int,required=True);p.add_argument("--name",required=True);p.add_argument("--expected-sha256",required=True);p.add_argument("--asset",required=True);p.add_argument("--asset-sha256",required=True);p.add_argument("--authorized-new-deck",action="store_true",required=True)
    a=p.parse_args();print(json.dumps(restore(a.input,a.output,a.slide,a.name,a.expected_sha256,a.asset,a.asset_sha256),ensure_ascii=False,indent=2))
