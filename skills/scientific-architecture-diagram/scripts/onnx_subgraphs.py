"""Validate explicitly declared, disjoint ONNX module boundaries."""
import argparse
import json
import onnx
from onnx.utils import Extractor

def verify(model, modules):
    onnx.checker.check_model(model)
    graph = model.graph
    names = [n.name for n in graph.node]
    if not all(names) or len(set(names)) != len(names):
        raise ValueError("Unique named operators required")
    seen = set()
    producers = {v: n.name for n in graph.node for v in n.output if v}
    consumers = {}
    for n in graph.node:
        for v in n.input:
            if v:
                consumers.setdefault(v, set()).add(n.name)
    outputs = {v.name for v in graph.output}
    constants = {v.name for v in graph.initializer}
    extractor = Extractor(onnx.shape_inference.infer_shapes(model))
    for module in modules:
        members = set(module["operators"])
        if not members or members & seen or not members <= set(names):
            raise ValueError("Invalid module membership")
        ins = {v for n in graph.node if n.name in members for v in n.input
               if v and v not in constants and producers.get(v) not in members}
        outs = {v for n in graph.node if n.name in members for v in n.output
                if v and (v in outputs or consumers.get(v, set()) - members)}
        if ins != set(module["inputs"]) or outs != set(module["outputs"]):
            raise ValueError("Module boundary mismatch")
        sub = extractor.extract_model(module["inputs"], module["outputs"])
        if {n.name for n in sub.graph.node} != members:
            raise ValueError("Extracted membership mismatch")
        onnx.checker.check_model(sub)
        seen |= members
    if seen != set(names):
        raise ValueError("Incomplete operator coverage")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("modules")
    args = p.parse_args()
    with open(args.modules, encoding="utf-8") as f:
        verify(onnx.load(args.model), json.load(f))
