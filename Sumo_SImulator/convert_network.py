import argparse
import os
import subprocess
import sys

SUPPORTED_EXTENSIONS = {
    ".net.xml": "--sumo-net-file",
    ".osm": "--osm-files",
    ".osm.xml": "--osm-files",
    ".visum": "--visum-files",
    ".vissim": "--vissim-files",
    ".xodr": "--opendrive-files",
    ".opendrive": "--opendrive-files",
    ".matsim": "--matsim-files",
    ".shp": "--shapefile",
    ".dbf": "--shapefile",
    ".shx": "--shapefile",
    ".edg.xml": "--plain-files",
    ".nod.xml": "--plain-files",
    ".con.xml": "--plain-files",
    ".tll.xml": "--plain-files",
}


def build_netconvert_args(inputs, output_file, extra_args=None):
    args = ["netconvert"]
    groups = {}

    for path in inputs:
        ext = os.path.splitext(path)[1].lower()
        if path.lower().endswith(".net.xml"):
            key = "--sumo-net-file"
        elif path.lower().endswith(".osm.xml"):
            key = "--osm-files"
        elif path.lower().endswith(".edg.xml") or path.lower().endswith(".nod.xml") or path.lower().endswith(".con.xml") or path.lower().endswith(".tll.xml"):
            key = "--plain-files"
        else:
            key = SUPPORTED_EXTENSIONS.get(ext)

        if key is None:
            raise ValueError(f"Unsupported input file extension: {path}")

        groups.setdefault(key, []).append(path)

    for key, paths in groups.items():
        args.append(key)
        args.append(",".join(paths))

    args.extend(["--output-file", output_file])
    if extra_args:
        args.extend(extra_args)
    return args


def main():
    parser = argparse.ArgumentParser(
        description="Convert supported road network files into SUMO .net.xml using netconvert."
    )
    parser.add_argument(
        "--input",
        nargs="+",
        required=True,
        help="One or more source network files to import. Supported extensions: .net.xml, .osm, .osm.xml, .edg.xml, .nod.xml, .con.xml, .tll.xml, .visum, .vissim, .xodr, .opendrive, .matsim, .shp, .shx, .dbf",
    )
    parser.add_argument(
        "--output",
        default="network.net.xml",
        help="Output SUMO network file path.",
    )
    parser.add_argument(
        "--geometry-split",
        help="Optional geometry.split value for netconvert.",
    )
    parser.add_argument(
        "--junctions-join-same",
        help="Optional junctions.join-same value for netconvert.",
    )
    parser.add_argument(
        "--edges-join",
        action="store_true",
        help="Enable edges.join when merging SUMO network files.",
    )
    parser.add_argument(
        "--extra",
        nargs=argparse.REMAINDER,
        help="Additional netconvert arguments to pass through.",
    )
    args = parser.parse_args()

    extra = []
    if args.geometry_split:
        extra.extend(["--geometry.split", args.geometry_split])
    if args.junctions_join_same:
        extra.extend(["--junctions.join-same", args.junctions_join_same])
    if args.edges_join:
        extra.append("--edges.join")
    if args.extra:
        extra.extend(args.extra)

    try:
        netconvert_args = build_netconvert_args(args.input, args.output, extra)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)

    print("Running netconvert with arguments:")
    print(" ".join(netconvert_args))

    result = subprocess.run(netconvert_args, capture_output=True, text=True)
    if result.returncode != 0:
        print("netconvert failed with exit code", result.returncode, file=sys.stderr)
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        sys.exit(result.returncode)

    print("Converted network written to", args.output)


if __name__ == "__main__":
    main()
