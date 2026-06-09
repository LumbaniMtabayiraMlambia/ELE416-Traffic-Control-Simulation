import argparse
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON = sys.executable


def run_command(command, cwd=None):
    result = subprocess.run(command, cwd=cwd or SCRIPT_DIR, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(command)}")


def main():
    parser = argparse.ArgumentParser(description="Convert network, run SUMO agent, and plot metrics.")
    parser.add_argument("--input-network", required=True, help="Input network file to convert or a SUMO .net.xml file.")
    parser.add_argument("--output-net", default="network.net.xml", help="Converted SUMO network output file.")
    parser.add_argument("--config", default="config.sumocfg", help="Base SUMO config file.")
    parser.add_argument("--log", default="metrics_pipeline.csv", help="CSV file for metrics logging.")
    parser.add_argument("--plot", default="metrics_pipeline.png", help="Output plot PNG.")
    parser.add_argument("--headless", action="store_true", help="Run the agent in headless SUMO mode.")
    parser.add_argument("--mode", choices=["dqn", "random"], default="dqn", help="Agent mode.")
    parser.add_argument("--plot-only", action="store_true", help="Only plot an existing metrics CSV.")
    args = parser.parse_args()

    if args.plot_only:
        run_command([PYTHON, "plot.py", "--input", args.log, "--out", args.plot])
        print("Plot completed.")
        return

    if not args.input_network.lower().endswith(".net.xml"):
        print(f"Converting network {args.input_network} to {args.output_net}...")
        run_command([PYTHON, "convert_network.py", "--input", args.input_network, "--output", args.output_net])
    else:
        print(f"Using existing SUMO network: {args.input_network}")
        if args.input_network != args.output_net:
            os.replace(args.input_network, args.output_net)

    print("Running SUMO agent...")
    agent_args = [PYTHON, "ai_agent.py", "--config", args.config, "--net-file", args.output_net, "--mode", args.mode, "--log", args.log]
    if args.headless:
        agent_args.append("--headless")
    run_command(agent_args)

    print("Plotting metrics...")
    run_command([PYTHON, "plot.py", "--input", args.log, "--out", args.plot])
    print("Pipeline complete: metrics ->", args.log, ", plot ->", args.plot)


if __name__ == "__main__":
    main()
