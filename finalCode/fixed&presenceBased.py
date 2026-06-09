import simpy
import random
import numpy as np
import matplotlib.pyplot as plt

import traci
import subprocess
import os

# ==============================
# PARAMETERS
# ==============================

SIM_TIME = 3600
GREEN = 30
YELLOW = 3
MIN_GREEN = 10   # for presence-based control

lanes = ["North", "South", "East", "West"]

arrival_rates = {
    "North": 8/60,
    "South": 6/60,
    "East": 10/60,
    "West": 7/60
}

service_rate = 12/60



def run_sumo(control_type):

    sumoBinary = "sumo-gui"   # use "sumo" if GUI fails
    sumoCmd = [sumoBinary, "-c", "sim.sumocfg"]

    traci.start(sumoCmd)

    step = 0

    cycle = 2*GREEN + 2*YELLOW + 2

    while step < SIM_TIME:

        # =========================
        # FIXED TIME CONTROL
        # =========================
        if control_type == "fixed":

            t = step % cycle

            if t < GREEN:
                traci.trafficlight.setRedYellowGreenState("0", "GGrr")

            elif t < GREEN + YELLOW:
                traci.trafficlight.setRedYellowGreenState("0", "yyrr")

            elif t < GREEN + YELLOW + 2:
                traci.trafficlight.setRedYellowGreenState("0", "rrrr")

            elif t < GREEN + YELLOW + 2 + GREEN:
                traci.trafficlight.setRedYellowGreenState("0", "rrGG")

            else:
                traci.trafficlight.setRedYellowGreenState("0", "rryy")

        # =========================
        # PRESENCE BASED CONTROL
        # =========================
        else:

            # count vehicles near intersection
            ns = len(traci.edge.getLastStepVehicleIDs("1i")) + \
                 len(traci.edge.getLastStepVehicleIDs("3i"))

            ew = len(traci.edge.getLastStepVehicleIDs("2i")) + \
                 len(traci.edge.getLastStepVehicleIDs("4i"))

            if ns >= ew:
                traci.trafficlight.setRedYellowGreenState("0", "GGrr")
            else:
                traci.trafficlight.setRedYellowGreenState("0", "rrGG")

        traci.simulationStep()
        step += 1

    traci.close()

# ==============================
# RANDOM ARRIVAL SECTION (WEEK 4)
# ==============================

def arrival_process(env, lane, signal, queues, waiting_times):

    while True:

        # Random arrival (Poisson with variation)
        dynamic_arrival = max(
            0.0001,
            arrival_rates[lane] * random.uniform(0.7, 1.3)
        )

        yield env.timeout(random.expovariate(dynamic_arrival))

        env.process(vehicle(env, lane, signal, queues, waiting_times))


# ==============================
# VEHICLE PROCESS
# ==============================

def vehicle(env, lane, signal, queues, waiting_times):

    arrival_time = env.now
    queues[lane].append(arrival_time)

    while True:

        if signal.state[lane] == "GREEN" and queues[lane][0] == arrival_time:

            queues[lane].pop(0)

            wait = env.now - arrival_time
            waiting_times[lane].append(wait)

            service_time = random.expovariate(service_rate)
            yield env.timeout(service_time)

            break

        yield env.timeout(1)


# ==============================
# FIXED-TIME CONTROL (WEEK 6)
# ==============================

class FixedTrafficLight:

    def __init__(self, env):
        self.env = env
        self.state = {lane: "RED" for lane in lanes}
        env.process(self.run())

    def run(self):

        while True:

            # NS GREEN
            self.state = {"North":"GREEN","South":"GREEN","East":"RED","West":"RED"}
            yield self.env.timeout(GREEN)

            # NS YELLOW
            self.state["North"] = "YELLOW"
            self.state["South"] = "YELLOW"
            yield self.env.timeout(YELLOW)

            # ALL RED
            self.state = {lane:"RED" for lane in lanes}
            yield self.env.timeout(2)

            # EW GREEN
            self.state = {"North":"RED","South":"RED","East":"GREEN","West":"GREEN"}
            yield self.env.timeout(GREEN)

            # EW YELLOW
            self.state["East"] = "YELLOW"
            self.state["West"] = "YELLOW"
            yield self.env.timeout(YELLOW)


# ==============================
# PRESENCE-BASED CONTROL (WEEK 8)
# ==============================

class PresenceTrafficLight:

    def __init__(self, env, queues):
        self.env = env
        self.queues = queues
        self.state = {lane: "RED" for lane in lanes}
        env.process(self.run())

    def run(self):

        while True:

            # Check which side has vehicles
            ns_demand = len(self.queues["North"]) + len(self.queues["South"])
            ew_demand = len(self.queues["East"]) + len(self.queues["West"])

            # Give green to the side with vehicles
            if ns_demand >= ew_demand:

                # NS GREEN
                self.state = {"North":"GREEN","South":"GREEN","East":"RED","West":"RED"}

                # Stay green while vehicles exist (presence-based logic)
                while (len(self.queues["North"]) + len(self.queues["South"]) > 0):
                    yield self.env.timeout(1)

                # Minimum green time safety
                yield self.env.timeout(MIN_GREEN)

                # YELLOW
                self.state["North"] = "YELLOW"
                self.state["South"] = "YELLOW"
                yield self.env.timeout(YELLOW)

            else:

                # EW GREEN
                self.state = {"North":"RED","South":"RED","East":"GREEN","West":"GREEN"}

                while (len(self.queues["East"]) + len(self.queues["West"]) > 0):
                    yield self.env.timeout(1)

                yield self.env.timeout(MIN_GREEN)

                self.state["East"] = "YELLOW"
                self.state["West"] = "YELLOW"
                yield self.env.timeout(YELLOW)

            # ALL RED
            self.state = {lane:"RED" for lane in lanes}
            yield self.env.timeout(2)


# ==============================
# MONITOR
# ==============================

def monitor(env, queues, queue_lengths, time_axis):

    while True:

        time_axis.append(env.now)

        for lane in lanes:
            queue_lengths[lane].append(len(queues[lane]))

        yield env.timeout(1)


# ==============================
# SIMULATION FUNCTION
# ==============================

def run_simulation(control_type):

    env = simpy.Environment()

    queues = {lane: [] for lane in lanes}
    waiting_times = {lane: [] for lane in lanes}
    queue_lengths = {lane: [] for lane in lanes}
    time_axis = []

    # Choose controller
    if control_type == "fixed":
        signal = FixedTrafficLight(env)
    else:
        signal = PresenceTrafficLight(env, queues)

    # Start processes
    for lane in lanes:
        env.process(arrival_process(env, lane, signal, queues, waiting_times))

    env.process(monitor(env, queues, queue_lengths, time_axis))

    env.run(until=SIM_TIME)

    return waiting_times, queue_lengths, time_axis


# ==============================
# RUN BOTH SYSTEMS
# ==============================

fixed_wait, fixed_queue, time_axis = run_simulation("fixed")
pres_wait, pres_queue, _ = run_simulation("presence")

# ==============================
# PLOTS (FIXED TIME)
# ==============================

for lane in lanes:
    plt.figure()
    plt.plot(time_axis, fixed_queue[lane])
    plt.title(f"Fixed-Time Queue - {lane}")
    plt.xlabel("Time")
    plt.ylabel("Queue Length")
    plt.grid()
    plt.show()

# ==============================
# PLOTS (PRESENCE BASED)
# ==============================

for lane in lanes:
    plt.figure()
    plt.plot(time_axis, pres_queue[lane])
    plt.title(f"Presence-Based Queue - {lane}")
    plt.xlabel("Time")
    plt.ylabel("Queue Length")
    plt.grid()
    plt.show()

# ==============================
# COMPARISON GRAPH
# ==============================

fixed_avg = [np.mean(fixed_wait[lane]) for lane in lanes]
pres_avg = [np.mean(pres_wait[lane]) for lane in lanes]

x = np.arange(len(lanes))

plt.figure()
plt.bar(x - 0.2, fixed_avg, width=0.4, label="Fixed")
plt.bar(x + 0.2, pres_avg, width=0.4, label="Presence")
plt.xticks(x, lanes)
plt.title("Average Waiting Time Comparison")
plt.ylabel("Seconds")
plt.legend()
plt.grid()
plt.show()


# ==============================
# RUN SUMO VISUALIZATION
# ==============================

run_sumo("fixed")
run_sumo("presence")