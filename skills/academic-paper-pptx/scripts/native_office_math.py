#!/usr/bin/env python3
"""V4.1.0 方案B：LaTeX -> MathML -> OMML 原生公式管线。

养根因：旧版靠 pandoc 转公式，依赖重且可能静默降级为图片/文本。
先验：latex2mathml 纯 Python 产 MathML，mathml2omml 纯 JS 产 OMML，二者均可固定版本。
闭环：任何歧义/不支持都 fail-closed 抛错，绝不降级；需外部依赖 latex2mathml 与 Node 包 mathml2omml。
"""
from __future__ import annotations
import os
import shutil
import subprocess
from pathlib import Path
from lxml import etree

M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
A14 = "http://schemas.microsoft.com/office/drawing/2010/main"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _resolve_node_module(node_module: str | None) -> str | None:
    """路径优先级：显式参数 > PPTX_MATHML2OMML/MATHML2OMML_JS > 常见位置。"""
    if node_module:
        return node_module if Path(node_module).is_file() else None
    for key in ("PPTX_MATHML2OMML", "MATHML2OMML_JS"):
        env = os.environ.get(key)
        if env and Path(env).is_file():
            return env
    script_dir = Path(__file__).resolve().parent
    for base in (script_dir, script_dir.parent, Path.cwd()):
        candidate = base / "node_modules" / "mathml2omml" / "dist" / "index.js"
        if candidate.is_file():
            return str(candidate)
    return None


def _strip_w(elem):
    """递归剔除 w 命名空间元素与属性（JS 包可能带入），保留公式核心结构。"""
    for el in list(elem):
        if isinstance(el.tag, str) and el.tag.startswith("{%s}" % W):
            elem.remove(el)
            continue
        _strip_w(el)
    for key in list(elem.attrib):
        if key.startswith("{%s}" % W):
            del elem.attrib[key]


def latex_to_word_omml(latex, node_module: str | None = None):
    if not latex or not latex.strip():
        raise ValueError("Empty LaTeX formula")
    from latex2mathml.converter import convert

    try:
        mathml = convert(latex.strip())
    except Exception as exc:
        raise RuntimeError("LaTeX -> MathML failed: %s" % exc)

    # [设计意图] 早期拦截歧义 MathML -> [先验] merror 代表 latex2mathml 无法解析 -> [闭环] fail-closed 不外传。
    if not mathml or not mathml.strip():
        raise RuntimeError("Empty MathML from latex2mathml")
    if "<merror" in mathml:
        raise RuntimeError("latex2mathml produced merror for this formula")
    if "<math" not in mathml:
        raise RuntimeError("latex2mathml produced no <math> element")

    js = _resolve_node_module(node_module)
    if not js:
        raise RuntimeError(
            "mathml2omml module not found: install mathml2omml, set MATHML2OMML_JS, or pass node_module"
        )
    if not shutil.which("node"):
        raise RuntimeError("node runtime not found on PATH")

    script = str(Path(__file__).resolve().parent / "mml2omml.mjs")
    run = subprocess.run(["node", script, js], input=mathml, capture_output=True, text=True, timeout=90)
    if run.returncode:
        raise RuntimeError("MathML -> OMML failed: " + run.stderr[-1500:])
    if not run.stdout.strip():
        raise RuntimeError("Empty OMML output from mathml2omml")

    try:
        parsed = etree.fromstring(run.stdout.strip().encode("utf-8"))
    except etree.XMLSyntaxError as exc:
        raise RuntimeError("Invalid OMML output: %s" % exc)

    omaths = parsed.findall(".//{%s}oMath" % M)
    if parsed.tag == "{%s}oMath" % M:
        omaths = [parsed] + omaths
    if len(omaths) != 1:
        raise RuntimeError("Expected exactly one native OMML equation, got %d" % len(omaths))

    source = omaths[0]
    clean = etree.Element("{%s}oMath" % M, nsmap={"m": M})
    for child in list(source):
        clean.append(child)
    if source.text and source.text.strip():
        clean.text = source.text
    _strip_w(clean)
    return etree.tostring(clean, encoding="utf-8")


def math_node(latex, size_pt=21, color="20242B"):
    if not (isinstance(color, str) and len(color) == 6 and all(c in "0123456789abcdefABCDEF" for c in color)):
        raise ValueError("Math color must be RGB hex")
    if not 0 < size_pt <= 400:
        raise ValueError("Invalid Office font size")
    omml = etree.fromstring(latex_to_word_omml(latex))
    for run in omml.iter("{%s}r" % M):
        style = etree.Element("{%s}rPr" % A, lang="en-US", sz=str(round(size_pt * 100)), dirty="0")
        fill = etree.SubElement(style, "{%s}solidFill" % A)
        etree.SubElement(fill, "{%s}srgbClr" % A, val=color.upper())
        etree.SubElement(style, "{%s}latin" % A, typeface="Cambria Math")
        mpr = run.find("{%s}rPr" % M)
        run.insert(list(run).index(mpr) + 1 if mpr is not None else 0, style)
    wrapper = etree.Element("{%s}m" % A14, nsmap={"a14": A14, "m": M, "a": A})
    wrapper.append(omml)
    return wrapper


def add_native_math(slide, x, y, w, h, latex, name, size_pt=21, color="20242B", align="center", node_module=None):
    from pptx.util import Inches
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

    if align not in ("center", "left", "right"):
        raise ValueError("Unsupported alignment")
    node = math_node(latex, size_pt, color)
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    shape.name = name
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para = tf.paragraphs[0]
    para.alignment = {"center": PP_ALIGN.CENTER, "left": PP_ALIGN.LEFT, "right": PP_ALIGN.RIGHT}[align]
    end = para._p.find("{%s}endParaRPr" % A)
    if end is not None:
        end.addprevious(node)
    else:
        para._p.append(node)
    if len(para._p.findall(".//{%s}oMath" % M)) != 1:
        raise RuntimeError("Native equation insertion failed")
    return shape
