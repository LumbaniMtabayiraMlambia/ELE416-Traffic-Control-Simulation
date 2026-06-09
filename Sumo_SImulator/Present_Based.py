import argparse
import traci

parser = argparse.ArgumentParser(description="Run density-based SUMO simulation")
parser.add_argument("--config", default="config.sumocfg", help="SUMO config file to use")
parser.add_argument("--steps", type=int, default=1000, help="Simulation steps to run")
args = parser.parse_args()

SUMO_BINARY = "sumo-gui"


def get_density_states():
    lanes = ["n_in_0", "s_in_0", "e_in_0", "w_in_0"]
    densities = []
    for lane in lanes:
        length = max(traci.lane.getLength(lane), 1.0)
        count = traci.lane.getLastStepVehicleNumber(lane)
        densities.append(count / length)
    return densities


def get_density_action():
    densities = get_density_states()
    ns_density = densities[0] + densities[1]
    ew_density = densities[2] + densities[3]
    try:
        current_phase = traci.trafficlight.getPhase("J")
    except Exception:
        current_phase = 0

    if abs(ns_density - ew_density) <= 0.10 * max(ns_density, ew_density, 1.0):
        desired_dir = 0 if current_phase in (0, 1) else 1
    else:
        desired_dir = 0 if ns_density > ew_density else 1

    if desired_dir == 0:
        if current_phase in (0, 1):
            return 0
        if current_phase == 2:
            return 3
        return 0
    else:
        if current_phase in (2, 3):
            return 2
        if current_phase == 0:
            return 1
        return 2


def run():
    traci.start([SUMO_BINARY, "-c", args.config])

    step = 0
    while step < args.steps:
        traci.simulationStep()
        phase = get_density_action()
        try:
            traci.trafficlight.setPhase("J", int(phase))
        except Exception as e:
            print("Warning: failed to set traffic light phase:", e)
        step += 1

    traci.close()


if __name__ == "__main__":
    run()
