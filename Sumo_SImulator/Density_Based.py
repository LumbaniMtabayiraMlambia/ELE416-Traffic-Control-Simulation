import traci

SUMO_BINARY = "sumo-gui"

def run():
    traci.start([SUMO_BINARY, "-c", "config.sumocfg"])

    step = 0
    while step < 1000:
        traci.simulationStep()

        n = traci.inductionloop.getLastStepVehicleNumber("loop_n")
        s = traci.inductionloop.getLastStepVehicleNumber("loop_s")
        e = traci.inductionloop.getLastStepVehicleNumber("loop_e")
        w = traci.inductionloop.getLastStepVehicleNumber("loop_w")

        # Use phase indices to avoid mismatching complete state string lengths.
        # Map (n+s) > (e+w) -> phase 0, else phase 2 (opposite green)
        try:
            phase = 0 if (n + s) > (e + w) else 2
            traci.trafficlight.setPhase("J", int(phase))
        except Exception as e:
            print("Warning: failed to set traffic light phase:", e)

        step += 1

    traci.close()

if __name__ == "__main__":
    run()