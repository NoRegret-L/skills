"""Optional official ONNX model validation; no claim of diagram/model equivalence."""
import argparse
import json
import onnx

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    parser.add_argument("output")
    parser.add_argument("--topology", action="store_true")
    args = parser.parse_args()
    model = onnx.load(args.model)
    onnx.checker.check_model(model)
    model = onnx.shape_inference.infer_shapes(model, check_type=True, strict_mode=True, data_prop=True)
    values = {}
    for value in list(model.graph.input) + list(model.graph.value_info) + list(model.graph.output):
        if not value.type.HasField("tensor_type"):
            continue
        tensor = value.type.tensor_type
        if not tensor.HasField("shape"):
            continue
        values[value.name] = [d.dim_value if d.HasField("dim_value") else d.dim_param if d.HasField("dim_param") else None for d in tensor.shape.dim]
    with open(args.output, "w", encoding="utf-8") as out:
        graph = model.graph
        topology = {"values": values, "nodes": [
            {"id": n.name, "op": n.op_type, "domain": n.domain, "inputs": list(n.input), "outputs": list(n.output), "attributes": {a.name: onnx.helper.get_attribute_value(a) for a in n.attribute if a.type in (onnx.AttributeProto.INT, onnx.AttributeProto.INTS)}, "unsupportedAttributes": [a.name for a in n.attribute if a.type not in (onnx.AttributeProto.INT, onnx.AttributeProto.INTS)]}
            for n in graph.node
        ]}
        json.dump(topology if args.topology else values, out, indent=2)

if __name__ == "__main__":
    main()
