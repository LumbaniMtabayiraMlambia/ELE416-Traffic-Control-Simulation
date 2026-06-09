# SUMO Simulator Project

This project contains a SUMO-based traffic simulation with a basic DQN agent (`ai_agent.py`) and a simple adaptive traffic light controller (`adaptive.py`).

## Network Import Support

SUMO's `netconvert` supports a wide range of network input formats, including:

- SUMO plain XML files: `*.edg.xml`, `*.nod.xml`, `*.con.xml`, `*.tll.xml`
- SUMO native networks: `*.net.xml`
- OpenStreetMap: `*.osm.xml`
- VISUM
- Vissim
- OpenDRIVE: `*.xodr`
- MATsim
- Shapefiles: `*.shp`, `*.shx`, `*.dbf`

This repository includes `convert_network.py`, a wrapper script to import and convert supported network sources into a SUMO `*.net.xml` file.

## How to use `convert_network.py`

Example: convert a single OSM file into `network.net.xml`:

```powershell
python convert_network.py --input map.osm.xml --output network.net.xml
```

Example: merge multiple SUMO networks into one:

```powershell
python convert_network.py --input part1.net.xml part2.net.xml --output merged.net.xml
```

Example: convert an OpenDRIVE file with geometry splitting:

```powershell
python convert_network.py --input map.xodr --output network.net.xml --geometry-split 10 --junctions-join-same 0.5
```

If you want to pass additional `netconvert` options directly, use `--extra`:

```powershell
python convert_network.py --input map.osm.xml --output network.net.xml --extra --tls.join
```

## Running the agent

After converting or loading a network, run the DQN agent:

```powershell
python ai_agent.py --headless --mode dqn --log metrics.csv
```

Or run the random baseline:

```powershell
python ai_agent.py --headless --mode random --log metrics_random.csv
```

Or run the density-based controller (now with smooth green/yellow phase transitions):

```powershell
python ai_agent.py --headless --mode density --log metrics_density.csv
```

Or run the standalone density controller:

```powershell
python density.py
```

### Using a custom network file

If you have a converted SUMO network file, override it with:

```powershell
python ai_agent.py --headless --mode dqn --net-file converted_network.net.xml --log metrics.csv
```

## Pipeline runner

A new helper script `run_pipeline.py` automates network conversion, agent execution, and plotting:

```powershell
python run_pipeline.py --input-network source.osm.xml --output-net network.net.xml --config config.sumocfg --mode dqn --log metrics_pipeline.csv --plot metrics_pipeline.png --headless
```

If the input file is already a SUMO network (`*.net.xml`), it will be used directly.

## Plotting results

Use `plot.py` to generate a PNG from a metrics CSV file:

```powershell
python plot.py --input metrics.csv --out metrics.png
```
