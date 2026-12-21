from pathlib import Path

import grpc_tools
from grpc_tools import protoc


def main():
    protobuf_include = Path(grpc_tools.__file__).parent / "_proto"
    result = protoc.main(
        [
            "grpc_tools.protoc",
            "-Iassignment2/proto",
            f"-I{protobuf_include}",
            "--python_out=assignment2/generated",
            "--grpc_python_out=assignment2/generated",
            "assignment2/proto/booking.proto",
        ]
    )
    if result:
        raise SystemExit(result)

    stub = Path("assignment2/generated/booking_pb2_grpc.py")
    generated = stub.read_text(encoding="utf-8")
    generated = generated.replace(
        "import booking_pb2 as booking__pb2",
        "from . import booking_pb2 as booking__pb2",
    )
    stub.write_text(generated, encoding="utf-8")
    print("Generated package-relative protobuf and gRPC stubs.")


if __name__ == "__main__":
    main()
