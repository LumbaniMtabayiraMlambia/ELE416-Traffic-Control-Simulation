import traci

traci.start(["sumo-gui", "-c", "config.sumocfg"])

for step in range(1000):
    traci.simulationStep()

traci.close()