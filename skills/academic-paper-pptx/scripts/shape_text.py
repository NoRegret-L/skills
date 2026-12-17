#!/usr/bin/env python3
"""Read shape text from raw OOXML without triggering python-pptx lazy XML writes."""

def frame_text(shape):
    # [根因] python-pptx 的 .text 访问会为 <a:p> 注入 endParaRPr，改变 shape XML。
    # [假设] fingerprint 直接对 c14n XML 取 sha256；任何文本读取都不应改变该字节流。
    # [闭环] 只读 <a:t> 节点，绕开所有会写 XML 的属性，指纹在读取前后保持一致。
    return "".join(node.text or "" for node in shape._element.xpath(".//a:t"))


def is_empty(shape):
    return not frame_text(shape).strip()
