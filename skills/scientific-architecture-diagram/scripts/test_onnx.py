import unittest
import numpy as np
import onnx
from onnx import helper, TensorProto
from onnx.reference import ReferenceEvaluator

class ReferenceTests(unittest.TestCase):
    def test_subgraph(self):
        from onnx_subgraphs import verify
        x = helper.make_tensor_value_info("x", TensorProto.FLOAT, [2])
        y = helper.make_tensor_value_info("y", TensorProto.FLOAT, [2])
        nodes = [helper.make_node("Relu", ["x"], ["z"], name="a"),
                 helper.make_node("Identity", ["z"], ["y"], name="b")]
        model = helper.make_model(helper.make_graph(nodes, "test", [x], [y]), opset_imports=[helper.make_opsetid("", 17)])
        modules = [{"operators": ["a"], "inputs": ["x"], "outputs": ["z"]},
                   {"operators": ["b"], "inputs": ["z"], "outputs": ["y"]}]
        verify(model, modules)
        modules[0]["outputs"] = ["y"]
        with self.assertRaisesRegex(ValueError, "boundary mismatch"):
            verify(model, modules)

    def test_transpose(self):
        x = helper.make_tensor_value_info("x", TensorProto.FLOAT, [2, 2])
        y = helper.make_tensor_value_info("y", TensorProto.FLOAT, [2, 2])
        data = np.array([[1, 2], [3, 4]], dtype=np.float32)
        for perm in ([1, 0], [0, 1]):
            node = helper.make_node("Transpose", ["x"], ["y"], name="transpose", perm=perm)
            model = helper.make_model(helper.make_graph([node], "test", [x], [y]), opset_imports=[helper.make_opsetid("", 17)])
            onnx.checker.check_model(model)
            actual = ReferenceEvaluator(model).run(None, {"x": data})[0]
            np.testing.assert_array_equal(actual, data.transpose(perm))

if __name__ == "__main__":
    unittest.main()
