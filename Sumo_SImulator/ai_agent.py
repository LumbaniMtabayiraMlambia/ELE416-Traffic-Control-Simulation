import traci
import random
import numpy as np
import argparse
import csv
import os
import signal
import sys
import tempfile
import xml.etree.ElementTree as ET

# Optional ML dependencies (fall back to random agent if unavailable)
try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    TORCH_AVAILABLE = True
except Exception:
    TORCH_AVAILABLE = False

SUMO_BINARY = "sumo-gui"
LOG_CSV = None
MODE = "dqn"
MIN_GREEN = 10
SIM_STEPS = 1000
current_phase = 0
last_phase_change_step = 0

# Neural Network
class DQN(nn.Module):
    def __init__(self):
        super(DQN, self).__init__()
        self.fc = nn.Sequential(
            nn.Linear(4, 32),
            nn.ReLU(),
            nn.Linear(32, 32),
            nn.ReLU(),
            nn.Linear(32, 2)
        )

    def forward(self, x):
        return self.fc(x)

if TORCH_AVAILABLE:
    model = DQN()
    optimizer = optim.Adam(model.parameters(), lr=0.001)
    loss_fn = nn.MSELoss()
else:
    model = None
    optimizer = None
    loss_fn = None

gamma = 0.9
epsilon = 1.0
epsilon_decay = 0.995
epsilon_min = 0.05

memory = []

def get_state():
    loops = ["loop_n", "loop_s", "loop_e", "loop_w"]
    state = [traci.inductionloop.getLastStepVehicleNumber(l) for l in loops]
    return np.array(state, dtype=np.float32)

def get_reward():
    vehs = traci.vehicle.getIDList()
    return -sum(traci.vehicle.getWaitingTime(v) for v in vehs)


def get_density_states():
    lanes = ["n_in_0", "s_in_0", "e_in_0", "w_in_0"]
    densities = []
    for lane in lanes:
        length = max(traci.lane.getLength(lane), 1.0)
        count = traci.lane.getLastStepVehicleNumber(lane)
        densities.append(count / length)
    return densities


def density_action(step):
    densities = get_density_states()
    ns_density = densities[0] + densities[1]
    ew_density = densities[2] + densities[3]
    try:
        current_phase = traci.trafficlight.getPhase("J")
    except Exception:
        current_phase = 0

    if step - last_phase_change_step < MIN_GREEN:
        return current_phase

    if abs(ns_density - ew_density) <= 0.10 * max(ns_density, ew_density, 1.0):
        desired_dir = 0 if current_phase in (0, 1) else 1
    else:
        desired_dir = 0 if ns_density > ew_density else 1

    if desired_dir == 0:
        if current_phase in (0, 1):
            return current_phase
        if current_phase == 2:
            return 3
        return 0
    else:
        if current_phase in (2, 3):
            return current_phase
        if current_phase == 0:
            return 1
        return 2


def get_metrics(step):
    loops = ["loop_n", "loop_s", "loop_e", "loop_w"]
    loop_counts = [traci.inductionloop.getLastStepVehicleNumber(l) for l in loops]
    vehs = traci.vehicle.getIDList()
    total_wait = sum(traci.vehicle.getWaitingTime(v) for v in vehs) if vehs else 0
    avg_wait = (total_wait / len(vehs)) if vehs else 0
    return {
        "step": step,
        "num_vehicles": len(vehs),
        "total_wait": total_wait,
        "avg_wait": avg_wait,
        "loop_n": loop_counts[0],
        "loop_s": loop_counts[1],
        "loop_e": loop_counts[2],
        "loop_w": loop_counts[3],
    }

def set_phase(action, step=None):
    global last_phase_change_step
    try:
        phase = int(action)
        if phase not in (0, 1, 2, 3):
            raise ValueError("Invalid phase")
        current = traci.trafficlight.getPhase("J")
        if phase != current:
            traci.trafficlight.setPhase("J", phase)
            if step is not None:
                last_phase_change_step = step
        else:
            traci.trafficlight.setPhase("J", phase)
    except Exception as e:
        print("Warning: failed to set traffic light phase:", e)


def choose_action(state, step):
    global epsilon
    if MODE == "density":
        return density_action(step)
    if random.random() < epsilon:
        action = random.randint(0,1)
    else:
        if TORCH_AVAILABLE and model is not None:
            with torch.no_grad():
                q = model(torch.tensor(state, dtype=torch.float32))
                action = int(torch.argmax(q).item())
        else:
            action = random.randint(0,1)
    # Map action 0->0 (NS), 1->2 (EW)
    return 0 if action == 0 else 2

def train():
    if MODE in ("random", "density"):
        return
    if len(memory) < 32:
        return

    batch = random.sample(memory, 32)

    for state, action, reward, next_state in batch:
        if not TORCH_AVAILABLE or model is None:
            return

        state_t = torch.tensor(state, dtype=torch.float32)
        next_t = torch.tensor(next_state, dtype=torch.float32)

        q_values = model(state_t)
        next_q = model(next_t)

        target = q_values.clone()
        target[action] = reward + gamma * torch.max(next_q)

        loss = loss_fn(q_values, target)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        # periodic checkpointing handled in run()

def save_model(path):
    if not TORCH_AVAILABLE or model is None:
        return
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        torch.save(model.state_dict(), path)
        print(f"Saved model to {path}")
    except Exception as e:
        print("Failed to save model:", e)

def load_model(path):
    if not TORCH_AVAILABLE or model is None:
        return False
    try:
        model.load_state_dict(torch.load(path))
        print(f"Loaded model from {path}")
        return True
    except Exception as e:
        print("No model loaded:", e)
        return False

def run():
    global epsilon

    step = 0
    state = get_state()

    # CSV logging setup if requested
    csv_file = None
    csv_writer = None
    if LOG_CSV:
        os.makedirs(os.path.dirname(LOG_CSV) or '.', exist_ok=True)
        csv_file = open(LOG_CSV, "w", newline='')
        csv_writer = csv.DictWriter(csv_file, fieldnames=["step","num_vehicles","total_wait","avg_wait","loop_n","loop_s","loop_e","loop_w"]) 
        csv_writer.writeheader()

    try:
        while SIM_STEPS is None or step < SIM_STEPS:
            traci.simulationStep()

            action = choose_action(state, step)
            set_phase(action, step)

            next_state = get_state()
            reward = get_reward()

            memory.append((state, action, reward, next_state))

            train()

            # log metrics
            if csv_writer:
                csv_writer.writerow(get_metrics(step))

            # periodic save
            if TORCH_AVAILABLE and model is not None and step % 200 == 0 and step > 0:
                save_model("checkpoints/model_step_%d.pt" % step)

            state = next_state
            step += 1

            if SIM_STEPS is None and traci.simulation.getMinExpectedNumber() == 0:
                break

        epsilon = max(epsilon * epsilon_decay, epsilon_min)

    except Exception as e:
        print("Simulation stopped with error:", e)
    finally:
        if csv_file:
            csv_file.close()
        try:
            traci.close()
        except Exception:
            pass
        # final save
        if TORCH_AVAILABLE and model is not None:
            save_model("checkpoints/model_final.pt")


def create_temp_config(base_config, net_file=None, route_file=None, additional_files=None):
    tree = ET.parse(base_config)
    root = tree.getroot()
    input_node = root.find("input")

    if net_file is not None:
        net_file_node = input_node.find("net-file")
        if net_file_node is None:
            net_file_node = ET.SubElement(input_node, "net-file")
        net_file_node.set("value", net_file)

    if route_file is not None:
        route_file_node = input_node.find("route-files")
        if route_file_node is None:
            route_file_node = ET.SubElement(input_node, "route-files")
        route_file_node.set("value", route_file)

    if additional_files is not None:
        additional_node = input_node.find("additional-files")
        if additional_node is None:
            additional_node = ET.SubElement(input_node, "additional-files")
        additional_node.set("value", additional_files)

    fd, temp_path = tempfile.mkstemp(suffix=".sumocfg", text=True)
    os.close(fd)
    tree.write(temp_path, encoding="utf-8", xml_declaration=True)
    return temp_path


def _signal_handler(sig, frame):
    print("Received interrupt, closing TraCI and exiting...")
    try:
        traci.close()
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run SUMO DQN agent")
    parser.add_argument("--config", default="kanengo.sumocfg", help="SUMO config file to use")
    parser.add_argument("--net-file", help="Override the net-file in the SUMO config")
    parser.add_argument("--route-file", help="Override the route-files in the SUMO config")
    parser.add_argument("--additional-files", help="Override the additional-files in the SUMO config")
    parser.add_argument("--headless", action="store_true", help="Use headless sumo (sumo) instead of sumo-gui")
    parser.add_argument("--mode", choices=["dqn","random","density"], default="dqn", help="Agent mode: dqn, random, or density")
    parser.add_argument("--min-green", type=int, default=10, help="Minimum green duration in simulation steps for density mode")
    parser.add_argument("--steps", type=int, default=1000, help="Simulation steps to run (use 0 to run until no vehicles remain)")
    parser.add_argument("--log", help="CSV file to write per-step metrics")
    args = parser.parse_args()

    if args.headless:
        SUMO_BINARY = "sumo"
    MODE = args.mode
    MIN_GREEN = max(1, args.min_green)
    LOG_CSV = args.log
    SIM_STEPS = None if args.steps == 0 else max(0, args.steps)

    signal.signal(signal.SIGINT, _signal_handler)

    config_path = args.config
    temp_config = None
    if args.net_file or args.route_file or args.additional_files:
        temp_config = create_temp_config(
            args.config,
            net_file=args.net_file,
            route_file=args.route_file,
            additional_files=args.additional_files,
        )
        config_path = temp_config

    try:
        traci.start([SUMO_BINARY, "-c", config_path])
    except Exception as e:
        print("Failed to start SUMO via TraCI:", e)
        print("Ensure SUMO is installed and on PATH, or run SUMO separately.")
    else:
        # if user requested random mode, force epsilon to 1 and skip training
        if MODE == "random":
            epsilon = 1.0
        run()

    if temp_config is not None:
        try:
            os.remove(temp_config)
        except OSError:
            pass